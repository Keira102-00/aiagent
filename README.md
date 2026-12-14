# AI Agent 股票研究系统

面向 AI Agent / LLM Application Engineer 求职展示的学习型工程项目。股票研究是演示场景；系统不构成投资建议。报告应区分可验证数据、引用来源、模型推断和限制。

## 项目能力

- FastAPI：研究 API、健康检查、文档导入、运行 trace；自动 OpenAPI 文档在 `/docs`。
- OpenAI tool calling 与 LangGraph：问题处理、RAG 上下文、工具调用、受限循环及报告整理。
- Financial MCP server：Alpha Vantage 行情、公司概况、估值指标、财报和新闻工具；行情与公司概况已接入研究 Agent。
- RAG：本地 Chroma、OpenAI `text-embedding-3-small`、ticker 过滤和 chunk 来源追踪，支持 UTF-8 `.txt`/`.md`。
- Multi-Agent 实验路由：市场、基本面、文档研究和综合步骤；默认单 Agent，收益需评估后再决定。
- Evaluation：固定题集、工具选择/引用 ID/来源覆盖/主题覆盖/任务成功代理指标，以及人工评分 rubric。
- Observability：run 和 step trace、耗时、错误类型、provider token 用量；单进程内存保存。
- Reliability/Security：有限重试、超时、短缓存、限流、schema 校验、文档路径/大小限制和不可信检索内容隔离。
- 轻量中文页面：问题输入、报告、来源、限制与执行 trace。

## 本地运行

需要 Python 3.12+。在项目根目录复制 `.env.example` 为 `.env`，至少配置 `OPENAI_API_KEY` 和 `FINANCIAL_DATA_API_KEY`。调用 RAG embedding 会使用 OpenAI API 并产生费用。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --reload
```

打开 `http://127.0.0.1:8000/` 使用页面，或在 `http://127.0.0.1:8000/docs` 调 API。

## Docker Compose

```bash
cp .env.example .env
# 编辑 .env 填入真实 API keys
mkdir -p knowledge_documents
docker compose up --build
```

访问 `http://127.0.0.1:8000/`。Compose 启动单个 backend；MCP server 由 backend 通过 stdio 子进程启动，Chroma 数据放在 named volume。没有启动 PostgreSQL 或 Redis，因为当前实现没有使用它们。导入文档须先放入 `knowledge_documents/`，容器对此目录只读。

## 导入公司资料

将自己有权使用的 `.txt` 或 `.md` 文件放入 `knowledge_documents/`，然后在 `/docs` 调用 `POST /api/knowledge/documents`，提供 `path`、`ticker`，可选 `title`、`source_url`。文档被限制在配置目录内；默认上限 2 MB/500 chunks。OpenAI Embeddings 会产生 API 费用。

## API 概览

| Method | Path | 用途 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| POST | `/api/research` | 单 Agent 研究 |
| POST | `/api/research/multi-agent` | Multi-Agent 实验 |
| GET | `/api/research/{run_id}` | 查询进程内研究报告 |
| GET | `/api/runs/{run_id}` | 查看 run/step trace |
| POST | `/api/knowledge/documents` | 导入本地允许目录中的文档 |

## Evaluation

在有效 API keys 和已准备的文档索引下运行：

```bash
python evaluation/run_evaluation.py
```

结果写入 `evaluation/reports/`。在线运行会调用模型和金融数据服务，可能产生费用。评估集有 30 条固定题，仍不足以证明生产质量；引用是否支持具体断言、答案相关性仍需人工复核。价格表未配置前，成本估算留空。

## CI 与测试

```bash
python -m compileall -q backend financial_data_mcp evaluation tests
python -m pytest -q
```

GitHub Actions 会安装依赖、做编译检查、运行测试并构建 Docker image。Docker build 需要可用 Docker daemon。

## 限制

- 行情数据受 Alpha Vantage 接口和账号额度限制；provider 失败时显式返回错误，不使用口径不明的替代数据。
- 当前 run、trace、cache 和 rate limit 都是进程内状态，重启丢失；多 worker 部署需迁移到共享存储。
- 文档仅支持纯文本/Markdown，未实现 PDF/HTML parser、hybrid retrieval 或 reranker。
- Multi-Agent 是研究原型，尚无足够评测证据说明优于单 Agent。
- 本地 stdio MCP server 由应用子进程启动；未提供远程 MCP transport 部署。
- 系统为学习演示用途，不应作为投资决策依据。

## 项目文档

- [架构说明](ARCHITECTURE.md)
- [开发计划和学习检查](DEVELOPMENT_PLAN.md)
- [评估说明](evaluation/README.md)
- [Financial MCP Server](financial_data_mcp/README.md)
- [面试讲解指南](INTERVIEW_GUIDE.md)
- [Demo 演示脚本](DEMO_SCRIPT.md)
- [最终验收状态](PROJECT_STATUS.md)
