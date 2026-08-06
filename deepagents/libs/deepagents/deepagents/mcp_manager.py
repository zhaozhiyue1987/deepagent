"""MCP server manager for DeepAgent.

This module manages MCP server configurations and provides helpers to
fetch tool lists from HTTP/SSE endpoints.
"""

import json
import os
import uuid
from datetime import datetime
from typing import Any, Optional

import httpx
from pydantic import BaseModel, Field


def _build_mcp_payload(method: str, params: dict[str, Any] | None, req_id: int) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or {},
        "id": req_id,
    }


class MCPServerConfig(BaseModel):
    """MCP server configuration."""
    server_id: str = Field(..., description="Unique server identifier")
    name: str = Field(..., description="Server display name")
    description: str = Field(default="", description="Server description")
    type: str = Field(default="http", description="Transport type: http, streamableHttp or sse")
    base_url: str = Field(default="", description="Base URL for http/sse transport")
    command: str = Field(default="", description="Command for stdio transport")
    args: list[str] = Field(default_factory=list, description="Arguments for stdio transport")
    env: dict[str, str] = Field(default_factory=dict, description="Environment variables")
    headers: dict[str, str] = Field(default_factory=dict, description="Extra HTTP headers")
    timeout: int = Field(default=60, description="Request timeout in seconds")
    night_mode: bool = Field(default=False, description="Run in night mode")
    advanced: dict[str, Any] = Field(default_factory=dict, description="Advanced settings")
    is_active: bool = Field(default=True, description="Whether server is active")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    tools: list[dict[str, Any]] = Field(default_factory=list, description="Cached tool list")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class MCPServerManager:
    """Manages MCP server configurations with JSON file persistence."""

    def __init__(self, storage_path: str = "data/mcp_servers.json"):
        """Initialize MCP server manager.

        Args:
            storage_path: Path to JSON file for MCP server storage
        """
        self.storage_path = storage_path
        self.servers: dict[str, MCPServerConfig] = {}
        self._load_servers()

    def _load_servers(self) -> None:
        """Load servers from storage."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for server_data in data:
                        server = MCPServerConfig(**server_data)
                        self.servers[server.server_id] = server
            except Exception as e:
                print(f"Warning: Failed to load MCP servers from {self.storage_path}: {e}")

    def _save_servers(self) -> None:
        """Save servers to storage."""
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(
                [server.model_dump(mode="json") for server in self.servers.values()],
                f,
                indent=2,
                ensure_ascii=False,
            )

    def create_server(
        self,
        name: str,
        description: str = "",
        type: str = "http",
        base_url: str = "",
        command: str = "",
        args: list[str] = None,
        env: dict[str, str] = None,
        headers: dict[str, str] = None,
        timeout: int = 60,
        night_mode: bool = False,
        advanced: dict[str, Any] = None,
        is_active: bool = True,
        metadata: dict[str, Any] = None,
    ) -> MCPServerConfig:
        """Create a new MCP server configuration."""
        server_id = f"mcp_{uuid.uuid4().hex[:8]}"
        server = MCPServerConfig(
            server_id=server_id,
            name=name,
            description=description,
            type=type,
            base_url=base_url,
            command=command,
            args=args or [],
            env=env or {},
            headers=headers or {},
            timeout=timeout,
            night_mode=night_mode,
            advanced=advanced or {},
            is_active=is_active,
            metadata=metadata or {},
        )
        self.servers[server_id] = server
        self._save_servers()
        return server

    def get_server(self, server_id: str) -> Optional[MCPServerConfig]:
        """Get MCP server by ID."""
        return self.servers.get(server_id)

    def list_servers(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[MCPServerConfig]:
        """List MCP servers with pagination."""
        servers_list = list(self.servers.values())
        return servers_list[offset:offset + limit]

    def update_server(
        self,
        server_id: str,
        **kwargs,
    ) -> Optional[MCPServerConfig]:
        """Update MCP server configuration."""
        if server_id not in self.servers:
            return None

        server = self.servers[server_id]
        for key, value in kwargs.items():
            if hasattr(server, key) and key not in ["server_id", "created_at"]:
                setattr(server, key, value)

        server.updated_at = datetime.now()
        self._save_servers()
        return server

    def delete_server(self, server_id: str) -> bool:
        """Delete MCP server."""
        if server_id not in self.servers:
            return False

        del self.servers[server_id]
        self._save_servers()
        return True

    async def fetch_tools(self, server_id: str) -> list[dict[str, Any]]:
        """Fetch tools list from an MCP server.

        Follows the MCP Streamable HTTP protocol:
        1. Send `initialize` request, capture `Mcp-Session-Id` header
        2. Send `notifications/initialized` notification
        3. Send `tools/list` request with session id

        Falls back to a single `tools/list` call for servers that don't
        require session negotiation.
        """
        server = self.get_server(server_id)
        if not server:
            raise ValueError(f"MCP server {server_id} not found")

        transport = server.type.lower()
        if transport not in ("http", "streamablehttp", "sse"):
            raise ValueError(f"Unsupported MCP transport type: {server.type}")

        base_url = server.base_url.rstrip("/")
        if not base_url:
            raise ValueError(f"MCP server {server_id} has no base_url")

        # Use a proxy-free httpx client for localhost gateway
        async with httpx.AsyncClient(proxy=None, timeout=server.timeout) as client:
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            headers.update(server.headers)

            # 注入 W3C traceparent 和业务身份头，使网关 MCP span 正确串链
            from deepagents.otel_config import inject_trace_and_business_headers
            inject_trace_and_business_headers(headers)
            candidates = [base_url, f"{base_url}/messages", f"{base_url}/mcp"]

            last_error = None
            data = None

            for url in candidates:
                try:
                    # Step 1: initialize to negotiate session
                    init_payload = {
                        "jsonrpc": "2.0",
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {},
                            "clientInfo": {"name": "deepagent", "version": "1.0"},
                        },
                        "id": 0,
                    }
                    resp = await client.post(url, json=init_payload, headers=headers)
                    resp.raise_for_status()
                    session_id = resp.headers.get("mcp-session-id")

                    if session_id:
                        # Step 2: send initialized notification (no id per MCP spec)
                        notif_payload = {
                            "jsonrpc": "2.0",
                            "method": "notifications/initialized",
                            "params": {},
                        }
                        notif_headers = dict(headers)
                        notif_headers["Mcp-Session-Id"] = session_id
                        await client.post(url, json=notif_payload, headers=notif_headers)

                        # Step 3: tools/list with session id
                        tools_payload = {
                            "jsonrpc": "2.0",
                            "method": "tools/list",
                            "params": {},
                            "id": 1,
                        }
                        tools_headers = dict(headers)
                        tools_headers["Mcp-Session-Id"] = session_id
                        resp = await client.post(url, json=tools_payload, headers=tools_headers)
                        resp.raise_for_status()
                        data = resp.json()
                    else:
                        # Server doesn't require session negotiation
                        tools_payload = {
                            "jsonrpc": "2.0",
                            "method": "tools/list",
                            "params": {},
                            "id": 1,
                        }
                        resp = await client.post(url, json=tools_payload, headers=headers)
                        resp.raise_for_status()
                        data = resp.json()
                    break
                except (httpx.HTTPStatusError, httpx.RequestError, json.JSONDecodeError) as e:
                    last_error = e
                    continue

            if data is None:
                raise ValueError(f"Failed to fetch tools from MCP server {server_id}: {last_error}")

        if "error" in data:
            err = data["error"]
            raise ValueError(f"MCP server returned error: {err.get('code')} - {err.get('message')}")

        tools = data.get("result", {}).get("tools", [])
        # Cache tools in server config so the UI can display tool count
        server.tools = tools
        server.updated_at = datetime.now()
        self._save_servers()
        return tools

    async def _negotiate_session(
        self,
        server: MCPServerConfig,
        client: httpx.AsyncClient,
        headers: dict[str, str],
    ) -> tuple[str, str]:
        """Negotiate an MCP session and return the negotiated endpoint URL and session id.

        Returns the endpoint URL that succeeded and the session id (may be empty).
        """
        base_url = server.base_url.rstrip("/")
        candidates = [base_url, f"{base_url}/messages", f"{base_url}/mcp"]

        init_payload = _build_mcp_payload(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "deepagent", "version": "1.0"},
            },
            0,
        )

        last_error: Exception | None = None
        for url in candidates:
            try:
                resp = await client.post(url, json=init_payload, headers=headers)
                resp.raise_for_status()
                session_id = resp.headers.get("mcp-session-id", "")
                if session_id:
                    # Notifications must not include an id per MCP spec
                    notif_payload = {
                        "jsonrpc": "2.0",
                        "method": "notifications/initialized",
                        "params": {},
                    }
                    notif_headers = dict(headers)
                    notif_headers["Mcp-Session-Id"] = session_id
                    await client.post(url, json=notif_payload, headers=notif_headers)
                return url, session_id
            except (httpx.HTTPStatusError, httpx.RequestError, json.JSONDecodeError) as e:
                last_error = e
                continue

        raise ValueError(
            f"Failed to negotiate MCP session with {server.server_id}: {last_error}"
        )

    async def call_tool(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> Any:
        """Call a tool on an MCP server and return the result content."""
        server = self.get_server(server_id)
        if not server:
            raise ValueError(f"MCP server {server_id} not found")

        transport = server.type.lower()
        if transport not in ("http", "streamablehttp", "sse"):
            raise ValueError(f"Unsupported MCP transport type: {server.type}")

        if not server.base_url:
            raise ValueError(f"MCP server {server_id} has no base_url")

        async with httpx.AsyncClient(proxy=None, timeout=server.timeout) as client:
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            headers.update(server.headers)

            # 注入 W3C traceparent 和业务身份头，使网关 MCP span 正确串链
            from deepagents.otel_config import inject_trace_and_business_headers
            inject_trace_and_business_headers(headers)

            url, session_id = await self._negotiate_session(server, client, headers)

            call_headers = dict(headers)
            if session_id:
                call_headers["Mcp-Session-Id"] = session_id

            call_payload = _build_mcp_payload(
                "tools/call",
                {"name": tool_name, "arguments": arguments},
                2,
            )
            resp = await client.post(url, json=call_payload, headers=call_headers)
            resp.raise_for_status()
            data = resp.json()

        if "error" in data:
            err = data["error"]
            raise ValueError(
                f"MCP server returned error: {err.get('code')} - {err.get('message')}"
            )

        result = data.get("result", {})
        contents = result.get("content", [])
        if not contents:
            return result

        # Extract text content from tool result; fall back to the full result dict
        text_parts = [
            item.get("text", "")
            for item in contents
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        if text_parts:
            return "\n".join(text_parts)
        return contents
