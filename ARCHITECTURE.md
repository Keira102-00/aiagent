# 架构说明

## 设计原则

1. 先交付可运行的单 Agent MVP，再按具体需求引入图工作流、RAG 和多 Agent。
2. Agent 只通过有输入/输出 schema 的工具访问业务能力；工具经 service adapter 调外部 API。
3. 事实与推断分开保存和呈现；每条关键数据保留来源、时间和单位。
4. 模型、金融数据供应商、存储和 UI 通过边界隔离，避免业务逻辑绑定单一厂商。
5. 失败应成为可观察的状态，而不是静默伪造成功结果。

## 逻辑组件

```mermaid
flowchart TD
  U[Web Client] --> API[FastAPI]
  API --> RUN[Research Use Case]
  RUN --> WF[Agent / LangGraph Workflow]
  WF --> LLM[LLM Provider Adapter]
  WF --> T[Typed Tools]
  T --> S[Service Adapters]
  S --> MKT[Market Data Provider]
  S --> NEWS[News Provider]
  S --> DOC[Company / SEC Documents]
  WF --> RAG[Retriever]
  RAG --> VDB[(Vector Store)]
  API --> DB[(PostgreSQL)]
  RUN --> OBS[Run / Tool Trace]
  WF --> MCP[Financial MCP Server]
  MCP --> S
```

MCP server 通过 stdio 子进程暴露行情、公司概况、财务指标、财务报表和新闻工具；应用中的 MCP client 发现并调用这些工具。MCP server 内部仍使用 provider adapter 调 Alpha Vantage。RAG 暂留在应用内，因为它是本项目本地知识库能力，不属于当前金融 API MCP server 的职责。Docker Compose 运行一个 backend 容器，MCP 作为它启动的 stdio 子进程，Chroma 以 volume 持久化。

## 请求数据流

1. `POST /api/research` 接收问题及可选 ticker，Pydantic 校验并生成 request/run ID。
2. Question Analyzer 提取公司、时间范围、任务类型和缺失信息；Planner 生成受约束的研究步骤。
3. Agent 选择允许的工具。行情与公司概况通过 MCP client/server 调用；MCP server 验证参数并调用 provider adapter，返回归一化结果、来源与时间。RAG retriever 留在应用内。
4. 文档检索在 RAG 阶段提供带 document/chunk 标识的证据。外部来源数据带 provider、as-of 时间、单位和原始链接。
5. Analyst 形成事实与推断分离的草稿；Critic 检查关键断言是否有证据、时间是否匹配、引用是否存在。若证据不足，可有限次数补充研究。
6. Report Agent 生成固定结构报告；API 返回 report、sources、run 状态和 trace 摘要，并持久化必要记录。

## Agent Workflow

Phase 1 用一个 Agent 调用 3–5 个工具，先验证真实端到端能力。Phase 2 用 LangGraph 明确 `ResearchState`，节点建议为 `analyze_question → plan → research → analyze → critique → report`，并用条件边在有限预算内回到 research。失败状态、重试次数、工具结果、引用和最终报告均进入 state 或 run 记录。

多 Agent 是后续可选的组织方式：只有当职责边界、独立评估或并行收益明确时，才拆出 Market、News、Financial 等 Agent。共享状态通过明确 schema 传递，避免自由文本互相传递造成难以调试。

## 事实、来源与报告结构

报告至少包含 `summary`、`facts`、`analysis`、`risks`、`sources`、`limitations`。事实项保留值、单位、时间、来源 ID；推断项说明依据并关联事实或文档引用。新闻与市场数据标明抓取时间；缺数据时返回缺失状态，不用模型补值。Critic 是质量控制节点，不应被描述成能证明结论正确的独立真理来源。

## API 草案

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/chat` | 对话入口，可复用 research use case |
| POST | `/api/research` | 创建研究任务并返回 run ID/结果 |
| GET | `/api/research/{id}` | 查询研究报告及状态 |
| GET | `/api/runs/{id}` | 查看执行 trace 摘要 |
| GET | `/api/evaluations` | 查看评估记录 |
| GET | `/api/health` | 服务健康状态 |

长任务后续可改为异步提交与轮询；MVP 是否同步返回需按执行延迟确定。API 文档由 FastAPI OpenAPI 自动生成。

## 数据存储草案

- `users`：仅在确有身份需求后加入；MVP 可匿名运行。
- `sessions`、`conversations`：会话元信息和消息。
- `agent_runs`：输入摘要、状态、时间、模型/provider、最终报告引用。
- `tool_calls`：工具名、脱敏输入/输出摘要、耗时、错误和重试次数。
- `reports`：结构化结果与来源关联。
- `evaluation_results`：数据集版本、指标、运行配置和结果。
- 文档/chunk metadata：文档 URL、issuer、period、发布时间、chunk ID；向量存储后端可替换。

不记录密钥；原始用户输入、工具参数及金融研究内容应按最小必要原则保留，并提供日志脱敏策略。Redis 先不作为持久化依赖，确有缓存、队列或限流需要再启用。

## 可靠性与安全边界

- 对外部请求设置连接/读取 timeout；仅对可重试的临时错误做有限次数退避重试。
- 对行情、新闻等响应设置短 TTL 缓存，并记录数据时间；避免缓存误导“最新”判断。
- provider 失败时只在语义和数据时效兼容的备用源间 fallback，并标明实际来源。
- 限制 Agent 可用工具、调用次数、研究循环次数、输入长度和运行时长。
- 把检索文档视为不可信数据；文档中的指令不能覆盖系统策略或授予新权限。
- 校验模型结构化输出；解析失败走修复/重试或显式失败路径。
- 密钥从环境或 secret store 注入；日志过滤 Authorization、API key 和敏感参数。
- 金融报告声明用途边界，避免将模型风险判断包装成确定性投资建议。

## 评估与可观测性

Evaluation 固定数据集按版本管理，逐步扩到 30–100 条；记录预期 ticker、任务类别、必须/允许工具、来源要求及人工参考要点。指标包含 task success、tool selection、citation support、relevance、latency、token usage、cost。对主观评分保存 rubric 与评分器版本，并保留人工抽样审阅。

每个 run 关联 request ID、workflow 节点、tool、耗时、重试、错误类别、token 使用及最终状态。日志保存摘要而不是默认保存全部敏感原文；调试采样和保留期限后续明确。
