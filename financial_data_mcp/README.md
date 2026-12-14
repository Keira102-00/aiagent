# Financial Data MCP Server

这是一个独立的 MCP server，通过 stdio 暴露金融数据工具。它把 Alpha Vantage 调用封装在服务端，Agent client 只看到工具名称、参数 schema 和归一化结果，不直接依赖供应商 API。

## 工具

- `get_stock_price(symbol)`：最近可用行情。
- `get_company_profile(symbol)`：公司概况和选定估值字段。
- `get_financial_metrics(symbol)`：市值、PE、forward PE 等字段。
- `get_financial_statements(symbol, statement)`：income、balance 或 cashflow 的近期年度/季度报表。
- `search_financial_news(query, ticker?)`：Alpha Vantage news sentiment feed。

所有工具都返回 `tool`、归一化 `data` 和 `source`（provider、URL、抓取时间）结构。MCP SDK 根据 Python 签名暴露输入 schema，参数在 server 内再次验证。

## 启动

在项目 `outputs/` 目录设置 `.env` 中的 `FINANCIAL_DATA_API_KEY`，运行：

```bash
.venv/bin/python -m financial_data_mcp.server
```

stdio 模式由 MCP host/client 拉起子进程，正常使用时不需要手动单独启动。调试工具清单可用项目 `FinancialMCPClient` 执行 `list_tools()`。

## 为什么使用 MCP

普通 API 是特定应用与服务之间的接口；MCP 定义了通用的 host/client/server 协议和工具发现/调用方式。金融能力在 server 中集中维护后，其他兼容 MCP 的 Agent host 可以复用相同工具契约。项目内部仍使用 service adapter，MCP server 只是 Agent 与金融能力之间可替换的协议边界，并不自动提升数据质量或安全性。

## 安全与限制

- API key 只在 MCP server 进程环境变量中读取，不随工具参数传输。
- 当前用 stdio 子进程传输，避免额外网络端口。
- provider 配额、数据授权及字段语义仍由 Alpha Vantage 和项目配置决定。
- 工具结果必须保留来源和抓取时间；provider 错误应显式暴露。
- 瞬时网络错误/timeout 有限重试，结果按短 TTL 缓存；provider 的配额/参数错误不重试。
