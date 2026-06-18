# GitHub Repo Searcher

LLM 驱动的 GitHub 仓库搜索系统 — 用自然语言描述需求，由 LLM 制定搜索策略并从 GitHub 筛选推荐最匹配的开源项目。

## 工作流程

```
用户输入 -> 意图解析(LLM) -> 搜索策略(LLM) -> GitHub搜索(API) -> 仓库分析(API) -> 打分排序(LLM) -> 推荐报告
```

LLM 先拆解需求、生成多组不同角度的搜索词，并行搜索后再让 LLM 对比评估结果。

## 技术栈

| 层次 | 选型 |
|------|------|
| LLM 接入 | LiteLLM（支持DeepSeek/OpenAI/Anthropic切换） |
| HTTP 客户端 | httpx + asyncio |
| 数据模型 | Pydantic v2 |
| 配置管理 | pydantic-settings |
| 数据验证 | Pydantic + JSON Schema |
| 包管理 | uv |

## 快速开始

```bash
# 1. 安装
git clone <repo-url>
cd github-repo-searcher
uv sync

# 2. 配置 API key
cp .env.example .env
# 编辑.env填入LLM_API_KEY和GITHUB_TOKEN

# 3. 搜索
uv run github-repo-searcher "find Python libraries for RAG, well documented"
```

## 项目结构

```
src/github_repo_searcher/
├── agents/
│   └── workflow.py      # 6-step 搜索 pipeline
├── tools/
│   ├── github_tools.py  # GitHub API 封装
│   └── text_utils.py    # README 清洗
├── models/
│   └── schemas.py       # Pydantic 数据模型
├── config/
│   └── settings.py      # 配置管理
├── evaluation/          # 评估指标和 benchmark
├── api/                 # FastAPI (待实现)
├── memory/              # 向量存储 (待实现)
└── main.py              # CLI 入口
```

## 评估(processing...)

项目包含独立的评估模块，支持：

- **Precision@K / Recall@K** — 前 K 个结果中有多少是相关的
- **MRR** — 第一个相关结果出现在第几位
- **NDCG@K** — 位置加权的排序质量
- **Hit Rate** — 是否至少找到一个相关结果


## License

MIT
