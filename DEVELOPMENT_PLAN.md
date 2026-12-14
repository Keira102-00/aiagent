# 开发计划

## 当前状态：Phase 9 — Docker & CI/CD（已完成基础版）

Phase 0–8 已完成基础版。Phase 6 评估集已扩至 30 条跨 5 个 ticker、6 种任务模式。Phase 9 增加轻量中文前端、Dockerfile/Compose、GitHub Actions、最终 README、demo 脚本和面试指南。编译与测试通过。Docker Compose 配置可解析；镜像构建因 Docker Hub 认证网络超时未完成；没有配置真实 API key，线上调用和评测也未运行。

## Phase 1 — 最小 MVP

实现 FastAPI、一个模型 provider adapter、单 Agent 和 3–5 个真实数据工具。建议工具先选行情、公司简介、财务指标、新闻搜索；文档检索可在数据源许可和接口确定后加入。完成请求校验、错误映射、超时、有限重试和最小 trace。验收：本地可运行，Agent 至少能按问题选择工具并回答，报告注明数据来源与时间。

学习重点：LLM API、Agent 与普通调用的区别、function/tool calling、JSON/Pydantic schema、provider abstraction、超时和重试。

## Phase 2 — LangGraph（已完成）

定义 state、节点、条件路由和有上限的研究循环；将失败纳入状态并可恢复。当前节点为问题准备、模型调用、工具执行、报告整理；工具循环有上限，LLM 配置错误可形成失败报告。已用三项测试覆盖循环路由、错误路由和缺少密钥的失败结果。

学习重点：State、Node、Edge、条件边、checkpoint、工作流与 Agent 的边界。

### Phase 2 学习检查

1. State 保存一次研究运行跨节点共享的数据；它不是 Python 全局变量，也不自动等同于数据库。
2. Node 是处理 state 并返回更新的步骤；Conditional Edge 读取当前 state 决定下一个节点。
3. 工具调用循环要有限，避免模型反复请求工具造成成本或延迟失控；错误进入状态后可以生成清晰失败结果。
4. 当前实现没有启用 LangGraph checkpoint，因此服务重启后不支持恢复运行。

## Phase 3 — RAG（已完成）

加入文档摄取、切块、metadata、embedding、检索与引用；先做简单向量检索，评估后再加入 hybrid search/reranker。当前接口支持本地 UTF-8 `.txt`/`.md`，切块长度 900 字符、重叠 120 字符；OpenAI embedding 存入持久化 Chroma，按 ticker 过滤并返回 chunk ID/来源 URL。已覆盖切块边界、格式拒绝和索引检索的测试。

学习重点：embedding、chunk 策略、向量检索、metadata filter、citation、检索评估。

### Phase 3 学习检查

1. Chunking 将长文档切成可检索片段；overlap 保留相邻片段边界的上下文。
2. Embedding 把文本编码成向量；向量库按语义相似度找相关片段，不等同于事实核验。
3. Metadata filter 将检索范围限制到 ticker；chunk ID 将报告中的证据追溯到文档片段。
4. 当前 retrieval 是 top-k dense vector search，没有 reranker，也没有检索质量 benchmark；结果质量仍需评估。

## Phase 4 — Multi-Agent 对照原型（已完成，收益待实测）

在基线 workflow 上按职责拆分市场、基本面、披露文件角色，独立取证并行运行，再综合结果；保留角色边界、来源和 trace。已准备 2 条固定问题和比较脚本。真实收益须运行 `evaluation/compare_workflows.py` 后人工比较证据支持、相关性、完整性、latency 和 token；当前默认仍为单 Agent，因为收益尚未证明。

学习重点：职责拆分、并行/串行协作、共享状态、协调成本和错误传播。

### Phase 4 学习检查

1. 市场、基本面、披露文件 Agent 各自输入相同问题，但接收不同证据并使用不同职责提示。
2. 并行缩短等待时间的潜力来自独立工作同时执行；它会增加模型调用次数、token 成本和最终综合步骤。
3. 单 Agent 与 Multi-Agent 必须在同一固定题集、同一数据快照/来源条件下比较，评估证据支持、引用、完整性、延迟与成本。
4. 两条样例题只能用于流程试跑，不能支撑“多 Agent 效果更好”的结论。

## Phase 5 — MCP（已完成）

实现独立 stdio Financial MCP server，暴露五个金融数据工具；应用通过 MCP client 建立子进程会话、发现并调用工具。单/多 Agent 的行情和公司概况调用已切换到 MCP。已验证 server 握手与五项工具发现，真实 provider 调用仍需有效 API key。操作和协议说明见 `financial_data_mcp/README.md`。

学习重点：MCP 的 client/server/tool 概念，与普通 HTTP API 的差异和适用边界。

### Phase 5 学习检查

1. MCP server 提供标准化工具协议；MCP client 建立连接、发现工具并转发调用。
2. 当前使用 stdio 子进程传输，因此不需要为 MCP 单独开放 HTTP 端口。
3. Server 封装 Alpha Vantage 的 schema 和错误；Agent 只依赖工具名/参数/归一化结果。
4. MCP 不保证来源质量、权限安全或更高准确率；仍需校验参数、限制可用工具并处理错误。

## Phase 6 — Evaluation（基础版已完成）

建立版本化固定题集（当前 6 条起始题，后续扩到 30–100 条）；实现工具选择 P/R/F1、规则型任务成功、来源覆盖、引用 ID 有效率、关键词主题覆盖、人工相关性 rubric、latency 与可选 token 字段。runner 输出 JSON 报告。成本暂不估算，需先确定模型价格配置。已用离线测试验证指标计算。

学习重点：离线评估、rubric、回归集、模型评分局限、人工校验。

### Phase 6 学习检查

1. Tool selection F1 比较工具选择，不代表最终答案正确。
2. Citation validity 检查引用 ID 是否存在；citation support 还要检查来源是否支撑具体断言。
3. 关键词覆盖是便宜的自动 proxy，不能替代语义相关性或事实核验。
4. 固定题与数据快照提高可比性；在线金融数据随时间变化，需记录来源和测试时间。
5. 未配置准确的模型价格前，不应把 token 数伪装成美元成本。

## Phase 7 — Observability

统一 run/tool/node trace，记录 request ID、耗时、token、成本估算、错误、重试与结束状态；提供查看单次运行的界面或 API。验收：能从一次错误报告定位失败节点和工具。

学习重点：结构化日志、trace/span、敏感信息处理、延迟和成本归因。

Phase 7 基础版已实现 trace registry、run ID、步骤 trace、节点和工具耗时、错误类型、OpenAI usage token 汇总、`GET /api/runs/{run_id}` 查询及脱敏摘要。成本保持 null；内存存储在进程重启后清空。

## Phase 8 — Reliability & Security

按真实调用路径完善 timeout、retry、fallback、cache、rate limit、输入/输出校验、prompt injection 防护、权限边界和密钥管理。验收：关键故障有明确状态、有限恢复策略和可观测记录。

学习重点：幂等、退避、缓存时效、故障分类、提示注入与最小权限。

Phase 8 基础版已实现：

- `/api/*` 进程内滑动窗口限流（health 除外）。
- Alpha Vantage timeout、网络/timeout 有限指数退避重试、300 秒默认 TTL cache。
- MCP initialize/tool call timeout；无法使用备用源时返回明确错误。
- Pydantic 校验 ticker、文档搜索参数和报告长度。
- 知识文档仅能从配置目录导入，并限制大小、格式和 chunk 数；RAG 内容作为不可信用户证据传入模型上下文。
- 外部 API 错误响应不回显底层异常文本；trace 只记录错误类别与脱敏摘要。

已添加单元测试覆盖限流、重试、缓存过期、schema 和路径/大小限制。限制：当前限流和缓存是进程本地实现；多 worker 部署需要共享后端；未配置等价的备用金融 provider，故 fallback 是显式失败而非切换数据源。

## Phase 9 — Docker & CI/CD（已完成基础版）

完成 Docker Compose、必要服务、GitHub Actions lint/test/build、部署说明和演示材料。按需纳入 PostgreSQL、Redis、向量存储及 MCP server；避免无用途的常驻服务。验收：新环境能按 README 启动，CI 能发现基础质量回归。

学习重点：容器、配置注入、服务健康检查、CI pipeline、集成测试边界。

Phase 9 已完成 Dockerfile、单容器 Compose（MCP stdio 子进程、Chroma named volume；不启动未使用的 PostgreSQL/Redis）、健康检查、GitHub Actions compile/test/image build、轻量前端、README、demo 脚本和面试指南。当前环境 Docker daemon 未启动，镜像 build 仍需在可用 daemon 或 CI 上验证。

## 每阶段学习闭环

每阶段提交前说明完成内容、文件变化、关键代码与设计理由、相关 Agent 工程知识；列出需要掌握的知识点并提出简短理解题。学习者确认理解/准备后再进入下一阶段，不一次性生成整个项目。

## 进入 Phase 1 前需确认的设计决策

1. MVP 首选金融数据源及其可用 API key/免费额度；否则实现前无法保证真实行情工具可调用。
2. MVP 首选 LLM provider；接口保持可替换，但第一阶段只接通一个。
3. 前端是否纳入 Phase 1；建议先用 FastAPI 文档或简单页面验证后端闭环。
4. 首期是否需要用户/会话持久化；建议先只存 run/report 所需最小数据。
