import asyncio

from backend.app.schemas import ResearchRequest
from backend.app.workflows import multi_agent


def test_multi_agent_requires_model_key(monkeypatch):
    monkeypatch.setattr(multi_agent.settings, "openai_api_key", "")
    try:
        asyncio.run(multi_agent.run_multi_agent_research(ResearchRequest(question="分析 NVDA 的数据中心增长风险", ticker="NVDA")))
    except RuntimeError as exc:
        assert "OPENAI_API_KEY" in str(exc)
    else:
        raise AssertionError("missing key should fail clearly")


def test_role_prompt_ownership_is_explicit():
    assert set(multi_agent.ROLE_PROMPTS) == {"market", "fundamentals", "documents"}
    assert "不可信" in multi_agent.ROLE_PROMPTS["documents"]


def test_mcp_server_exposes_five_financial_tools():
    from financial_data_mcp.server import mcp

    names = {tool.name for tool in mcp._tool_manager.list_tools()}
    assert names == {
        "get_stock_price",
        "get_company_profile",
        "get_financial_metrics",
        "get_financial_statements",
        "search_financial_news",
    }
