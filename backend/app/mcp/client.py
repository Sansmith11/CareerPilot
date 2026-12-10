"""MCP client with tool discovery, schema inspection, and validated invocation."""

from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Callable

from app.config import settings


class CareerPilotMCPClient:
    """Connect to the independent MCP server over HTTP or a managed stdio child."""

    def __init__(self, client_factory: Callable[[], Any] | None = None):
        self._client_factory = client_factory or self._make_client

    def _make_client(self):
        from mcp import Client

        mcp_url = settings.mcp_server_url
        if not mcp_url and settings.mcp_server_hostport:
            mcp_url = f"http://{settings.mcp_server_hostport}/mcp"
        if mcp_url:
            return Client(mcp_url, raise_exceptions=True, read_timeout_seconds=45)
        backend_root = Path(__file__).resolve().parents[2]
        environment = os.environ.copy()
        environment["DATABASE_URL"] = settings.database_url
        environment.setdefault("LOG_LEVEL", settings.log_level)
        from mcp.client.stdio import StdioServerParameters

        server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp.server"],
            env=environment,
            cwd=str(backend_root),
        )
        return Client(server, raise_exceptions=True, read_timeout_seconds=45)

    @asynccontextmanager
    async def _connect(self) -> AsyncIterator[Any]:
        async with self._client_factory() as client:
            yield client

    async def discover_tools(self) -> list[dict[str, Any]]:
        """Discover server tools and return their names, descriptions, and schemas."""
        async with self._connect() as client:
            listing = await client.list_tools()
            return [tool.model_dump(mode="json", by_alias=True) for tool in listing.tools]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """Verify the tool is discoverable, invoke it, and normalize structured output."""
        async with self._connect() as client:
            listing = await client.list_tools()
            if name not in {tool.name for tool in listing.tools}:
                raise ValueError(f"MCP server does not expose tool {name!r}")
            result = await client.call_tool(name, arguments)
            if getattr(result, "is_error", False):
                text_parts = [getattr(item, "text", "") for item in getattr(result, "content", [])]
                raise RuntimeError(f"MCP tool {name} failed: {' '.join(part for part in text_parts if part)}")
            structured = getattr(result, "structured_content", None)
            if structured is not None:
                return structured
            text_parts = [getattr(item, "text", "") for item in getattr(result, "content", [])]
            body = "\n".join(part for part in text_parts if part)
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                return body
