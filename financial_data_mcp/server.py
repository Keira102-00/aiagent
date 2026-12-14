"""Financial MCP server exposing normalized provider-backed tools over stdio."""

from datetime import UTC, datetime
import logging
import asyncio
import time

import httpx
from mcp.server.fastmcp import FastMCP

from backend.app.config import settings

mcp = FastMCP("financial-data-mcp-server")
logging.basicConfig(level=logging.WARNING)
_cache: dict[str, tuple[float, dict]] = {}


async def _fetch(function: str, symbol: str) -> dict:
    if not settings.financial_data_api_key:
        raise ValueError("FINANCIAL_DATA_API_KEY is not configured")
    cache_key = f"{function}:{symbol}"
    cached = _cache.get(cache_key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    for attempt in range(max(0, settings.max_tool_retries) + 1):
        try:
            async with httpx.AsyncClient(timeout=settings.external_api_timeout_seconds) as client:
                response = await client.get(settings.financial_data_base_url, params={"function": function, "symbol": symbol, "apikey": settings.financial_data_api_key})
                response.raise_for_status()
                payload = response.json()
            break
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt >= settings.max_tool_retries:
                raise ValueError(f"Financial provider unavailable ({exc.__class__.__name__})") from exc
            await asyncio.sleep(0.2 * (2**attempt))
    message = payload.get("Error Message") or payload.get("Note") or payload.get("Information")
    if message:
        raise ValueError(str(message))
    _cache[cache_key] = (time.monotonic() + settings.financial_cache_ttl_seconds, payload)
    return payload


def _envelope(tool: str, data: dict, function: str) -> dict:
    return {
        "tool": tool,
        "data": data,
        "source": {
            "id": f"{tool}:alpha-vantage",
            "name": f"Alpha Vantage {function}",
            "url": "https://www.alphavantage.co/documentation/",
            "retrieved_at": datetime.now(UTC).isoformat(),
        },
    }


@mcp.tool()
async def get_stock_price(symbol: str) -> dict:
    """Return latest available quote and change for a stock ticker."""
    symbol = symbol.strip().upper()
    if not symbol or len(symbol) > 12:
        raise ValueError("symbol must contain 1 to 12 characters")
    payload = await _fetch("GLOBAL_QUOTE", symbol)
    quote = payload.get("Global Quote") or {}
    if not quote:
        raise ValueError(f"No quote returned for {symbol}")
    return _envelope("get_stock_price", {"symbol": symbol, "price": quote.get("05. price"), "change_percent": quote.get("10. change percent"), "latest_trading_day": quote.get("07. latest trading day")}, "Global Quote")


@mcp.tool()
async def get_company_profile(symbol: str) -> dict:
    """Return company overview and selected valuation fields."""
    symbol = symbol.strip().upper()
    if not symbol or len(symbol) > 12:
        raise ValueError("symbol must contain 1 to 12 characters")
    payload = await _fetch("OVERVIEW", symbol)
    if not payload.get("Symbol"):
        raise ValueError(f"No company overview returned for {symbol}")
    fields = ("Symbol", "Name", "Exchange", "Sector", "Industry", "MarketCapitalization", "PERatio", "ForwardPE", "Description")
    return _envelope("get_company_profile", {key: payload.get(key) for key in fields}, "Company Overview")


@mcp.tool()
async def get_financial_metrics(symbol: str) -> dict:
    """Return selected financial/valuation metrics from company overview."""
    result = await get_company_profile(symbol)
    result["tool"] = "get_financial_metrics"
    keys = ("Symbol", "MarketCapitalization", "PERatio", "ForwardPE")
    result["data"] = {key: result["data"].get(key) for key in keys}
    return result


@mcp.tool()
async def get_financial_statements(symbol: str, statement: str = "income") -> dict:
    """Return latest annual and quarterly statement rows (income, balance, cashflow)."""
    symbol = symbol.strip().upper()
    functions = {"income": "INCOME_STATEMENT", "balance": "BALANCE_SHEET", "cashflow": "CASH_FLOW"}
    if statement not in functions:
        raise ValueError("statement must be income, balance, or cashflow")
    payload = await _fetch(functions[statement], symbol)
    annual_key, quarterly_key = "annualReports", "quarterlyReports"
    if annual_key not in payload and quarterly_key not in payload:
        raise ValueError(f"No {statement} statements returned for {symbol}")
    return _envelope("get_financial_statements", {"symbol": symbol, "statement": statement, "annual": (payload.get(annual_key) or [])[:2], "quarterly": (payload.get(quarterly_key) or [])[:4]}, functions[statement])


@mcp.tool()
async def search_financial_news(query: str, ticker: str | None = None) -> dict:
    """Search news via Alpha Vantage NEWS_SENTIMENT and return normalized articles."""
    params = {"function": "NEWS_SENTIMENT", "apikey": settings.financial_data_api_key, "limit": "10", "sort": "LATEST"}
    if ticker:
        params["tickers"] = ticker.strip().upper()
    else:
        params["topics"] = query[:100]
    if not settings.financial_data_api_key:
        raise ValueError("FINANCIAL_DATA_API_KEY is not configured")
    cache_key = f"NEWS_SENTIMENT:{ticker or query[:100]}"
    cached = _cache.get(cache_key)
    if cached and cached[0] > time.monotonic():
        payload = cached[1]
    else:
        for attempt in range(max(0, settings.max_tool_retries) + 1):
            try:
                async with httpx.AsyncClient(timeout=settings.external_api_timeout_seconds) as client:
                    response = await client.get(settings.financial_data_base_url, params=params)
                    response.raise_for_status()
                    payload = response.json()
                break
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt >= settings.max_tool_retries:
                    raise ValueError(f"Financial provider unavailable ({exc.__class__.__name__})") from exc
                await asyncio.sleep(0.2 * (2**attempt))
    if payload.get("Note") or payload.get("Information"):
        raise ValueError(str(payload.get("Note") or payload.get("Information")))
    _cache[cache_key] = (time.monotonic() + settings.financial_cache_ttl_seconds, payload)
    articles = [{"title": item.get("title"), "url": item.get("url"), "time_published": item.get("time_published"), "summary": item.get("summary"), "source": item.get("source")} for item in payload.get("feed", [])[:10]]
    return _envelope("search_financial_news", {"query": query, "ticker": ticker, "articles": articles}, "News Sentiment")


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
