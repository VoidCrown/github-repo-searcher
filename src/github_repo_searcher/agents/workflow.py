"""6-step search pipeline: LLM for analysis/ranking, GitHub API for search.

Step 1: 解析用户意图 (LLM)
Step 2: 生成搜索策略 (LLM)
Step 3: 并行搜索 (GitHub API)
Step 4: 获取仓库详情 (GitHub API)
Step 5: 打分排序 (LLM)
Step 6: 组装报告
"""

import asyncio
import json
from typing import Any

from litellm import acompletion

from ..config.settings import Settings
from ..tools.github_tools import GitHubToolkit
from ..models.schemas import (
    RepoSummary,
    RepoDetail,
    SearchQuery,
    Recommendation,
    SearchResult,
)


# Prompt模板 

QUERY_ANALYSIS_PROMPT = """You are a search query analyzer. Given a user's natural language request about finding GitHub repositories, extract the structured requirements.

Output ONLY valid JSON (no markdown, no explanation) with this schema:
{{
    "domains": ["list of relevant technical domains, e.g. 'web framework', 'CLI tool'"],
    "languages": ["preferred programming languages, empty if not specified"],
    "use_case": "brief description of what the user wants to build/do",
    "quality_requirements": ["e.g. 'well-documented', 'active maintenance', 'popular'"]
}}

User request: {user_query}
"""


SEARCH_PLANNING_PROMPT = """You are a GitHub search strategist. Given the analyzed requirements, generate 2-3 different GitHub search queries to find the best repositories.

Each query should approach the problem from a DIFFERENT angle (e.g., different keywords, different focus areas). Use GitHub search syntax.

Requirements:
{analysis_json}

Output ONLY valid JSON (no markdown) with this schema:
{{
    "queries": [
        {{
            "query": "the GitHub search query string",
            "language": "language filter or null",
            "sort_by": ""stars" | "updated" | "forks"",
            "reason": "why this query approach"
        }}
    ]
}}
"""


SCORING_PROMPT = """You are a repository evaluator. Given a user's requirements and a list of GitHub repositories, score each repository on how well it matches the user's needs.

Score from 0-100 based on:
- Relevance to the user's use case
- Popularity (stars, forks)
- Activity (recent updates)
- Documentation quality (README)
- Community health (open issues, license)

User requirements: {user_query}

Repositories to evaluate:
{repos_json}

Output ONLY valid JSON (no markdown) with this schema:
{{
    "recommendations": [
        {{
            "full_name": "owner/repo",
            "score": 85,
            "reason": "One sentence explaining why this is a good fit"
        }}
    ]
}}

Only include repos with score >= 40. Sort by score descending. Return top 5 at most.
"""


# ------------------------ SearchWorkflow ------------------------

class SearchWorkflow:
    """6-step pipeline for GitHub repo search.

    每个 step 是独立方法，输入输出类型明确。
    后续可逐步替换单个 step 为 Agent 决策。
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.tools = GitHubToolkit(token=settings.github_token)

    # Step 1: 解析查询意图

    async def analyze_query(self, user_query: str) -> dict[str, Any]:
        """LLM 解析用户输入，输出结构化需求字典。"""
        prompt = QUERY_ANALYSIS_PROMPT.format(user_query=user_query)
        response_json = await self._call_llm(prompt, {"type": "json_object"})

        default = {
            "domains": [],
            "languages": [],
            "use_case": user_query,
            "quality_requirements": [],
        }
        if not response_json:
            return default

        try:
            response = json.loads(response_json)
        except json.JSONDecodeError:
            return default

        return {
            "domains": response.get("domains", []),
            "languages": response.get("languages", []),
            "use_case": response.get("use_case", user_query),
            "quality_requirements": response.get("quality_requirements", []),
        }

    # Step 2: 生成搜索策略

    async def plan_searches(self, analysis: dict[str, Any]) -> list[SearchQuery]:
        """LLM 根据需求生成 2-3 组不同的搜索关键词。"""
        prompt = SEARCH_PLANNING_PROMPT.format(analysis_json=analysis)
        response = await self._call_llm(prompt, {"type": "json_object"})

        if not response:
            return []

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            return []

        results = []
        for q in data.get("queries", []):
            results.append(SearchQuery(
                query=q.get("query", ""),
                language=q.get("language"),
                sort_by=q.get("sort_by", "stars"),
                reason=q.get("reason", ""),
            ))
        return results

    # Step 3: 并行搜索 

    async def execute_searches(
        self, queries: list[SearchQuery]
    ) -> list[RepoSummary]:
        """并行执行多组搜索，去重后按 stars 降序排列。"""
        tasks = [
            self.tools.search_repositories(
                query=q.query,
                language=q.language,
                sort=q.sort_by,
            )
            for q in queries
        ]

        responses = await asyncio.gather(*tasks)

        seen = set()
        results = []
        for batch in responses:
            for repo in batch:
                if repo.full_name not in seen:
                    results.append(repo)
                    seen.add(repo.full_name)

        results.sort(key=lambda r: r.watchers, reverse=True)
        return results[:self.settings.max_search_results]

    # Step 4: 获取详情 

    async def collect_details(
        self, repos: list[RepoSummary], top_n: int = 10
    ) -> list[RepoDetail]:
        """并行获取 top-N 仓库的详细信息。"""
        repos = repos[:top_n]
        tasks = [self.tools.get_repo_details(r.full_name) for r in repos]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r is not None]

    #  Step 5: 打分排序 

    async def step5_score_and_rank(
        self, user_query: str, repos: list[RepoDetail]
    ) -> list[Recommendation]:
        """LLM 批量打分，为每个仓库生成推荐理由。"""

        if not repos:
            return []

        # 构建轻量 payload
        payload = []
        for repo in repos:
            payload.append({
                "full_name": repo.full_name,
                "description": repo.description,
                "stars": repo.watchers,
                "language": repo.language,
                "topics": repo.topics,
                "forks": repo.forks,
                "open_issues": repo.open_issues,
                "last_commit": repo.last_commit_date,
                "readme_snippet": repo.readme_preview,
            })

        prompt = SCORING_PROMPT.format(
            user_query=user_query,
            repos_json=json.dumps(payload, ensure_ascii=False),
        )
        response = await self._call_llm(prompt, {"type": "json_object"})

        if not response:
            return []

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            return []

        # full_name -> RepoDetail 索引
        repo_map = {r.full_name: r for r in repos}

        results = []
        for item in data.get("recommendations", []):
            name = item.get("full_name", "")
            matched = repo_map.get(name)
            if matched is None:
                continue

            summary = RepoSummary(
                full_name=matched.full_name,
                html_url=matched.html_url,
                language=matched.language,
                description=matched.description,
                updated_at=matched.updated_at,
                watchers=matched.watchers,
                topics=matched.topics,
            )
            results.append(Recommendation(
                repo=summary,
                score=item.get("score", 0),
                reason=item.get("reason", ""),
            ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results

    # Step 6: 组装报告 

    async def step6_assemble_result(
        self,
        user_query: str,
        recommendations: list[Recommendation],
        total_candidates: int,
        search_summary: str = "",
    ) -> SearchResult:
        """组装最终 SearchResult。"""
        return SearchResult(
            query=user_query,
            recommendations=recommendations,
            search_summary=(
                search_summary
                or f"Evaluated {total_candidates} repositories, "
                f"recommending top {len(recommendations)}."
            ),
            total_candidates=total_candidates,
        )

    # 主流程 
    async def run(self, user_query: str) -> SearchResult:
        """执行完整搜索流程。"""
        analysis = await self.analyze_query(user_query)
        search_queries = await self.plan_searches(analysis)
        candidates = await self.execute_searches(search_queries)

        if not candidates:
            return SearchResult(
                query=user_query,
                recommendations=[],
                search_summary="No repositories found.",
                total_candidates=0,
            )

        details = await self.collect_details(candidates)
        recommendations = await self.step5_score_and_rank(user_query, details)

        return await self.step6_assemble_result(
            user_query=user_query,
            recommendations=recommendations,
            total_candidates=len(candidates),
        )

    async def close(self) -> None:
        await self.tools.close()

    #  辅助方法 

    async def _call_llm(
        self, prompt: str, response_format: dict | None = None
    ) -> str:
        """调用 LiteLLM，统一处理错误和 JSON 提取。"""
        kwargs = {}
        if response_format:
            kwargs["response_format"] = response_format

        try:
            response = await acompletion(
                model=self.settings.litellm_model,
                messages=[{"role": "user", "content": prompt}],
                api_key=self.settings.llm_api_key,
                api_base=self.settings.llm_api_base,
                temperature=self.settings.llm_temperature,
                max_tokens=self.settings.llm_max_tokens,
                **kwargs,
            )
        except Exception as e:
            print(f"LLM call error: {e}")
            return ""

        return response.choices[0].message.content
