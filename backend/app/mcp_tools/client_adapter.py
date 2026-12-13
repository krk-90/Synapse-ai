"""Real MCP client adapter connecting agents to Synapse MCP tool servers."""

import json
import logging
from typing import Any

import anyio
from mcp.client.session import ClientSession
from mcp.server.mcpserver import MCPServer
from mcp.shared.memory import create_client_server_memory_streams

logger = logging.getLogger(__name__)


class MCPToolAdapter:
    """Invokes tools on an MCPServer over an initialized MCP ClientSession."""

    def __init__(self, server: MCPServer) -> None:
        self.server = server

    async def list_tools(self) -> list[str]:
        """Discover exposed tool names via MCP list_tools."""
        lowlevel = self.server._lowlevel_server
        async with create_client_server_memory_streams() as (client_streams, server_streams):
            c_read, c_write = client_streams
            s_read, s_write = server_streams
            async with anyio.create_task_group() as tg:
                tg.start_soon(
                    lowlevel.run,
                    s_read,
                    s_write,
                    lowlevel.create_initialization_options(),
                )
                try:
                    async with ClientSession(c_read, c_write) as session:
                        await session.initialize()
                        tools_result = await session.list_tools()
                        return [tool.name for tool in tools_result.tools]
                finally:
                    tg.cancel_scope.cancel()

    async def call_tool(
        self, tool_name: str, arguments: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Execute an MCP tool call over a full MCP ClientSession lifecycle."""
        lowlevel = self.server._lowlevel_server
        async with create_client_server_memory_streams() as (client_streams, server_streams):
            c_read, c_write = client_streams
            s_read, s_write = server_streams
            async with anyio.create_task_group() as tg:
                tg.start_soon(
                    lowlevel.run,
                    s_read,
                    s_write,
                    lowlevel.create_initialization_options(),
                )
                try:
                    async with ClientSession(c_read, c_write) as session:
                        await session.initialize()
                        result = await session.call_tool(tool_name, arguments or {})
                finally:
                    tg.cancel_scope.cancel()

        if getattr(result, "is_error", False) or getattr(result, "isError", False):
            err_texts = [
                getattr(c, "text", str(c)) for c in (getattr(result, "content", None) or [])
            ]
            raise RuntimeError(f"MCP tool '{tool_name}' failed: {' '.join(err_texts)}")

        structured = getattr(result, "structured_content", None) or getattr(
            result, "structuredContent", None
        )
        if isinstance(structured, dict):
            return structured

        for item in getattr(result, "content", None) or []:
            text = getattr(item, "text", None)
            if text:
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                    return {"result": parsed}
                except json.JSONDecodeError:
                    return {"text": text}
        return {}
