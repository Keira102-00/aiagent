from backend.app.services.mcp_financial_client import FinancialMCPClient
from backend.app.schemas import ToolResult


class ProviderError(RuntimeError):
    pass


async def get_stock_price(symbol: str) -> ToolResult:
    async with FinancialMCPClient() as client:
        return await client.call_tool("get_stock_price", {"symbol": symbol.upper()})


async def get_company_overview(symbol: str) -> ToolResult:
    async with FinancialMCPClient() as client:
        return await client.call_tool("get_company_profile", {"symbol": symbol.upper()})
