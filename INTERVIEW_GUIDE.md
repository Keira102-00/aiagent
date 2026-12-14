# 面试讲解指南

## 30 秒项目介绍

我做了一个股票研究场景的 LLM Agent 工程演示。用户提出研究问题后，FastAPI 接收请求，LangGraph 管理状态与步骤，模型根据 schema 选择行情/公司概况 MCP 工具或本地 RAG 检索。系统把事实、来源、推断和限制分开，并提供运行 trace。重点是展示 Agent 工程、工具边界、评估和失败处理，不是金融预测产品。

## 为什么用 Agent

普通 LLM 请求在固定流程中只生成文本。本项目的问题需要按输入决定是否查询行情、公司资料或文档，因此用 tool calling 让模型在允许的工具集合内选择动作。控制循环和权限仍由应用代码负责，模型不直接访问任意 API。

## Tool calling 与 schema

工具 schema 描述名称、参数类型和必填项，帮助模型生成可解析参数。应用仍使用 Pydantic 再校验，因为模型输出可能无效或恶意。工具经 MCP client/server 和 service adapter 请求供应商。timeout、有限重试、错误归一化和来源元数据在边界处理。

## LangGraph

State 是一次研究跨节点共享的数据；Node 是处理状态的步骤；conditional edge 决定接下来执行工具还是整理报告。相比隐式 Python 循环，图结构更容易观察和测试。目前没有启用持久 checkpoint，因此不能跨进程恢复。

## RAG

本地 UTF-8 文档分 chunk，用 OpenAI embedding 转成向量并写入 Chroma；检索按 ticker metadata 过滤，返回 chunk ID 作为证据定位。向量相似度只用于找相关文本，不证明事实正确。当前无 PDF parser、hybrid search 或 reranker，引用支持仍需人工检查。

## Multi-Agent

实验版按市场、基本面和披露文件划分角色并行研究，再由综合步骤汇总。拆分的理由是角色提示和证据来源不同；代价是更多模型调用、token 和故障面。默认单 Agent，因为当前小型题集不足以证明 Multi-Agent 的质量收益。

## MCP

MCP server 把 Alpha Vantage 能力标准化成可发现工具；client 查询 schema 并调用工具。当前用 stdio 子进程，无须额外监听端口。MCP 让不同 host 复用同一工具协议，但不保证数据源准确、授权或安全。

## Evaluation

题集记录预期工具、来源类型、关键词主题和回答要求。自动指标包括工具 precision/recall/F1、规则型任务成功、引用 ID 有效率、来源覆盖、主题覆盖和延迟。关键词与规则只做代理指标；语义相关性和 citation support 需要人工 rubric。未配置模型价格时不把 token 换算成美元。

## Reliability 与安全

单进程限流、财务数据短 TTL、网络/timeout 有限退避、工具输入 schema、文档目录 allowlist、文件大小/chunk 上限和不可信检索证据隔离。当前无等价备用数据提供者时选择明确失败，避免口径变化。多 worker 需把限流和缓存迁移到共享存储。

## 已知技术债

- trace、reports、sessions 未持久化；重启会丢失。
- 市场/基本面/新闻数据工具接入范围仍有限，财报与新闻 MCP 工具尚未进入主 Agent 工具集合。
- 数据集规模小，缺少冻结数据 fixture 和人工标注结果。
- 缺少真实部署、用户认证、审计和多租户隔离。
- Docker/CI 配置已提供，但需要在目标仓库和目标 Docker 环境实际跑 CI。
