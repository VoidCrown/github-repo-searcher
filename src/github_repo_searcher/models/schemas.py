"""用于搜索的数据模型"""

from pydantic import BaseModel, Field
from typing import Literal


class RepoSummary(BaseModel):
    """GitHub repository的简要信息（搜索结果显示用）。"""
    full_name: str
    html_url: str | None
    language: str | None
    description: str |None
    updated_at: str # ISO format date string
    watchers: int
    topics: list[str]



class RepoDetail(RepoSummary):
    """GitHub repository的详细信息（单个仓库深度分析用）。"""
    license: dict | None
    forks: int
    open_issues: int
    readme_preview: str | None # README 前 500 字符
    last_commit_date: str | None


class SearchQuery(BaseModel):
    """Agent生成的搜索查询。"""
    query: str
    language: str | None
    sort_by: Literal["stars",  "updated", "forks"] # "stars" | "updated" | "forks"
    reason: str # 为什么选择这个查询策略


class Recommendation(BaseModel):
    """单条推荐结果，包含评分和推荐理由。"""
    repo: RepoSummary
    score: float
    reason: str


class SearchResult(BaseModel):
    """Agent 搜索的最终输出。"""
    query: str
    recommendations: list[Recommendation]
    search_summary: str
    total_candidates: int
