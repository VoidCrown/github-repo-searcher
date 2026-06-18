"""GitHub API 工具封装：搜索，详情，趋势。"""

import httpx, asyncio, json, base64
from datetime import date, timedelta

from ..models.schemas import RepoSummary, RepoDetail
from ..tools.text_utils import strip_markdown


class GitHubToolkit:
    """GitHub API操作集合"""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: str = "") -> None:
        self._token = token
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.AsyncClient(headers=headers, base_url=self.BASE_URL)

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()

    async def search_repositories(
        self,
        query: str,
        language: str | None = None,
        sort: str | None = None,
        per_page: int = 10,
    ) -> list[RepoSummary]:
        """搜索GitHub仓库。

        GitHub Search API: GET /search/repositories
        """
        q = query
        if language:
            q = q + f" language:{language}"
        params = {"q": q, "per_page": per_page}
        if sort:
            params["sort"] = sort

        r = await self._client.get("/search/repositories", params=params)
        if r.status_code != 200:
            print(f"search error! status={r.status_code}")
            return []

        repos = r.json()["items"]
        results = []
        for repo in repos:
            results.append(RepoSummary(
                full_name=repo["full_name"],
                html_url=repo["html_url"],
                language=repo["language"],
                description=repo["description"],
                updated_at=repo["updated_at"],
                watchers=repo["watchers"],
                topics=repo["topics"],
            ))
        return results

    async def get_repo_details(self, full_name: str) -> RepoDetail | None:
        """获取仓库详细信息。

        并发请求 /repos/{full_name} 和 /repos/{full_name}/readme。
        仓库不存在时返回 None。
        """
        repo_resp, readme_resp = await asyncio.gather(
            self._client.get(f"/repos/{full_name}"),
            self._client.get(f"/repos/{full_name}/readme"),
        )

        if repo_resp.status_code != 200:
            print(f"get_repo_details error! status={repo_resp.status_code}")
            return None

        repo = repo_resp.json()

        # README 清洗
        if readme_resp.status_code == 200:
            raw = base64.b64decode(readme_resp.json()["content"]).decode()
            readme = strip_markdown(raw)
        else:
            readme = None

        last_commit_date = repo.get("pushed_at")

        return RepoDetail(
            full_name=repo["full_name"],
            html_url=repo["html_url"],
            language=repo["language"],
            description=repo["description"],
            updated_at=repo["updated_at"],
            watchers=repo.get("stargazers_count", repo.get("watchers", 0)),
            topics=repo["topics"],
            license=repo["license"],
            forks=repo["forks"],
            open_issues=repo["open_issues"],
            readme_preview=readme[:500] if readme else None,
            last_commit_date=last_commit_date,
        )

    async def get_trending(
        self,
        query: str,
        language: str | None = None,
        since: str = "weekly",
        per_page: int = 10,
    ) -> list[RepoSummary]:
        """获取趋势仓库：按 stars 排序，限定时间范围。

        通过 GitHub Search API 模拟 trending：
        添加 created:>= 时间过滤 + stars 下限。
        """
        q = query
        if language:
            q = q + f" language:{language}"

        today = date.today()
        time_map = {"daily": 1, "weekly": 7, "monthly": 30}
        if since in time_map:
            since_date = today - timedelta(days=time_map[since])
            q += f" created:>={since_date}"

        q += " stars:>10"

        params = {"q": q, "per_page": per_page, "sort": "stars"}
        r = await self._client.get("/search/repositories", params=params)
        if r.status_code != 200:
            print(f"trending error! status={r.status_code}")
            return []

        repos = r.json()["items"]
        results = []
        for repo in repos:
            results.append(RepoSummary(
                full_name=repo["full_name"],
                html_url=repo["html_url"],
                language=repo["language"],
                description=repo["description"],
                updated_at=repo["updated_at"],
                watchers=repo["watchers"],
                topics=repo["topics"],
            ))
        return results


# OpenAI function-calling schema（供后续 ReAct Agent 使用）
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_repositories",
            "description": "使用关键词搜索 GitHub 仓库",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词(支持 GitHub 搜索语法)"},
                    "language": {"type": "string", "description": "编程语言过滤"},
                    "sort": {"type": "string", "description": "排序: stars, forks, updated"},
                    "per_page": {"type": "integer", "description": "返回数量(最大100)", "maximum": 10},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_repo_details",
            "description": "获取指定仓库的详细信息，包括 README 预览",
            "parameters": {
                "type": "object",
                "properties": {
                    "full_name": {"type": "string", "description": "仓库全名，如 'langchain-ai/langgraph'"},
                },
                "required": ["full_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_trending",
            "description": "获取近期趋势仓库，按 stars 和时间范围过滤",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "language": {"type": "string", "description": "编程语言过滤"},
                    "since": {"type": "string", "enum": ["daily", "weekly", "monthly"]},
                    "per_page": {"type": "integer", "description": "返回数量(最大100)", "maximum": 10},
                },
                "required": ["query"],
            },
        },
    },
]
