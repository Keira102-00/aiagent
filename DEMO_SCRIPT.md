# Demo 演示脚本（约 5 分钟）

## 演示前

1. 配置 OpenAI 与 Alpha Vantage API keys。
2. 在 `knowledge_documents/` 放入可合法使用的公司 `.md`/`.txt` 披露资料。
3. 启动 API：`uvicorn backend.app.main:app --reload`。
4. 在 `/docs` 导入文档，确认返回索引 chunk 数。

## 演示流程

1. 打开首页，输入 ticker `NVDA`，提问“结合公司披露资料概括数据中心增长驱动与风险”。
2. 展示报告中的分析、来源、chunk 标识、限制和 Agent trace。
3. 在 `/api/runs/{run_id}` 展示节点、RAG、模型和工具调用耗时及可用 token。
4. 在 `/docs` 查看单 Agent 与 Multi-Agent API；解释 Multi-Agent 是实验对照，不默认启用。
5. 展示 `evaluation/datasets/phase6_v1.json`、运行评估脚本和 JSON 结果结构；说明引用支持需人工审阅。
6. 展示 `financial_data_mcp/README.md` 与工具清单，解释 Agent/MCP client/server/provider 的边界。

## 收尾说明

强调这是工程演示而不是投资建议；provider、文档和模型响应会变化，失败时系统显式报告限制。可以用 Docker Compose 启动单容器 backend，MCP server 由 stdio 子进程启动。
