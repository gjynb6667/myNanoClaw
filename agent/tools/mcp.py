from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.tools.base import Tool


class MCPClientManager:
    def __init__(self, mcp_config: dict):
        self._config = mcp_config or {}
        self._context_managers: dict[str, Any] = {}
        self._session_managers: dict[str, Any] = {}
        self._sessions: dict[str, ClientSession] = {}
        self._tools: list[MCPTool] = []

    async def _connect_one(self, server_name: str, server_config: dict) -> None:
        command = server_config.get("command")
        args = server_config.get("args", [])
        env = server_config.get("env", None)

        if not isinstance(command, str) or not command.strip():
            raise ValueError("mcp server command 不能为空")
        if args is None:
            args = []
        if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
            raise ValueError("mcp server args 必须是字符串列表")
        if env is not None and not isinstance(env, dict):
            raise ValueError("mcp server env 必须是 dict 或不传")

        params = StdioServerParameters(command=command, args=args, env=env)

        cm = stdio_client(params)
        read, write = await cm.__aenter__()
        self._context_managers[server_name] = cm

        sm = ClientSession(read, write)
        session = await sm.__aenter__()
        self._session_managers[server_name] = sm

        await session.initialize()
        self._sessions[server_name] = session

        tool_list = await session.list_tools()
        tools = getattr(tool_list, "tools", None)
        if tools is None:
            tools = tool_list

        for t in tools or []:
            tool_name = getattr(t, "name", "") or ""
            description = getattr(t, "description", "") or ""
            input_schema = getattr(t, "inputSchema", None) or getattr(t, "input_schema", None) or {}
            if not isinstance(input_schema, dict):
                input_schema = {}
            self._tools.append(
                MCPTool(
                    client_manager=self,
                    server_name=server_name,
                    tool_name=tool_name,
                    description=description,
                    input_schema=input_schema,
                )
            )

        print(f"[MCP] connected: {server_name}, tools={len(tools or [])}", flush=True)

    async def connect_all(self, timeout: float = 30.0) -> None:
        for server_name, server_config in (self._config or {}).items():
            try:
                await asyncio.wait_for(self._connect_one(server_name, server_config), timeout=timeout)
            except Exception as exc:
                print(f"[!] MCP connect failed: {server_name}: {exc}", flush=True)
                continue

    def get_tools(self) -> list[Tool]:
        return list(self._tools)

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> str:
        session = self._sessions.get(server_name)
        if session is None:
            return f"[!] MCP server not connected: {server_name}"

        try:
            result = await session.call_tool(tool_name, arguments or {})
        except Exception as exc:
            return f"[!] MCP tool call failed: {server_name}.{tool_name}: {exc}"

        return self._format_call_result(result)

    async def shutdown(self) -> None:
        for server_name, sm in list(self._session_managers.items()):
            try:
                await sm.__aexit__(None, None, None)
            except Exception:
                pass

        for server_name, cm in list(self._context_managers.items()):
            try:
                await cm.__aexit__(None, None, None)
            except Exception:
                pass

        self._session_managers.clear()
        self._context_managers.clear()
        self._sessions.clear()
        self._tools.clear()

    def _format_call_result(self, result: Any) -> str:
        content = getattr(result, "content", None)
        if content is None:
            return str(getattr(result, "result", result))

        if isinstance(content, str):
            return content

        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                    continue
                text = getattr(item, "text", None)
                if isinstance(text, str):
                    parts.append(text)
                    continue
                if isinstance(item, dict):
                    if isinstance(item.get("text"), str):
                        parts.append(item["text"])
                    else:
                        parts.append(json.dumps(item, ensure_ascii=False))
                    continue
                parts.append(str(item))
            return "\n".join(parts).strip()

        return str(content)


class MCPTool(Tool):
    def __init__(
        self,
        client_manager: MCPClientManager,
        server_name: str,
        tool_name: str,
        description: str,
        input_schema: dict,
    ) -> None:
        self._client_manager = client_manager
        self._server_name = server_name
        self._tool_name = tool_name
        self._description = description
        self._input_schema = input_schema or {"type": "object", "properties": {}}

    @property
    def name(self) -> str:
        return f"{self._server_name}__{self._tool_name}"

    @property
    def description(self) -> str:
        return self._description

    @property
    def parameters(self) -> dict:
        return self._input_schema

    async def execute(self, **kwargs: Any) -> str:
        return await self._client_manager.call_tool(self._server_name, self._tool_name, kwargs)

    def to_function_definition(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self._input_schema,
            },
        }

