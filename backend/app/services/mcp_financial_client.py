"""Small MCP client adapter for the standalone Financial MCP server."""

import json
import asyncio
import shlex
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from backend.app.config import settings
from backend.app.schemas import Source, ToolResult


class FinancialMCPClient:
    def __init__(self):
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None

    async def __aenter__(self):
        cwd = Path(__file__).resolve().parents[3]
        command = settings.mcp_server_command
        if command.startswith("."):
            command = str(cwd / command)
        args = shlex.split(settings.mcp_server_args.replace(",", " "))
        import os

        child_env = dict(os.environ)
        child_env.update({
            "FINANCIAL_DATA_API_KEY": settings.financial_data_api_key,
            "FINANCIAL_DATA_BASE_URL": settings.financial_data_base_url,
            "EXTERNAL_API_TIMEOUT_SECONDS": str(settings.external_api_timeout_seconds),
            "MAX_TOOL_RETRIES": str(settings.max_tool_retries),
            "FINANCIAL_CACHE_TTL_SECONDS": str(settings.financial_cache_ttl_seconds),
        })
        params = StdioServerParameters(command=command, args=args, env=child_env, cwd=str(cwd))
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await asyncio.wait_for(self._session.initialize(), timeout=settings.external_api_timeout_seconds)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self._stack.aclose()

    async def list_tools(self) -> list[dict[str, Any]]:
        if not self._session:
            raise RuntimeError("MCP session is not initialized")
        result = await self._session.list_tools()
        return [{"name": item.name, "description": item.description or "", "inputSchema": item.inputSchema} for item in result.tools]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        if not self._session:
            raise RuntimeError("MCP session is not initialized")
        result = await asyncio.wait_for(self._session.call_tool(name, arguments), timeout=settings.external_api_timeout_seconds + 2)
        if result.isError:
            message = " ".join(block.text for block in result.content if hasattr(block, "text"))
            raise RuntimeError(message or f"MCP tool {name} failed")
        text_blocks = [block.text for block in result.content if hasattr(block, "text")]
        if not text_blocks:
            raise RuntimeError(f"MCP tool {name} returned no text result")
        payload = json.loads("\n".join(text_blocks))
        return ToolResult(name=payload["tool"], data=payload["data"], source=Source(**payload["source"]))
