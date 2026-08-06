"""Agent factory for creating DeepAgent instances from application configurations.

This module maps AppConfig to create_deep_agent() parameters,
managing model creation, subagent assembly, and checkpointer/store injection.
"""

import asyncio
import os
from typing import Any, Optional

import httpx
from langchain_core.tools import BaseTool, StructuredTool
from langchain_openai import ChatOpenAI
from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel, Field, create_model
import subprocess

from .models import AppConfig
from .otel_config import TraceInjectingAsyncClient, TraceInjectingSyncClient


# 创建不走系统代理的 httpx 客户端，用于访问本地模型网关
# 使用 send() 重写而非 event_hooks，确保在 LangGraph 深层 async 调用链中
# traceparent 仍能正确注入（event_hooks 可能在 context 丢失时失效）
_http_client = TraceInjectingSyncClient(proxy=None)
_async_http_client = TraceInjectingAsyncClient(proxy=None)

# Skill 文件在 StateBackend 中的虚拟根目录
SKILL_BACKEND_ROOT = "/skills"


class ChatModel(ChatDeepSeek):
    """OpenAI-compatible chat model that preserves reasoning_content across turns.

    Some local gateways (e.g. max01/kimi-k2.6) return `reasoning_content` for
    thinking-mode responses and require the same field to be echoed on the next
    request. LangChain's ChatOpenAI strips non-standard fields, so we override
    `_get_request_payload` to include `reasoning_content` for assistant messages.
    """

    def _get_request_payload(
        self,
        input_,
        *,
        stop=None,
        **kwargs: Any,
    ) -> dict:
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        for lc_msg, msg_dict in zip(input_, payload.get("messages", [])):
            if (
                msg_dict.get("role") == "assistant"
                and (reasoning := lc_msg.additional_kwargs.get("reasoning_content"))
            ):
                msg_dict["reasoning_content"] = reasoning
        return payload


def _build_tool_schema(input_schema: dict[str, Any]) -> type[BaseModel]:
    """Convert an MCP input schema to a Pydantic model for StructuredTool."""
    from pydantic import Field

    properties = input_schema.get("properties", {}) if input_schema else {}
    required = set(input_schema.get("required", []) if input_schema else [])

    fields: dict[str, tuple[Any, Any]] = {}
    for name, prop in properties.items():
        prop_type = prop.get("type", "string")
        description = prop.get("description", "")
        is_required = name in required

        if prop_type == "integer":
            py_type = int
        elif prop_type == "number":
            py_type = float
        elif prop_type == "boolean":
            py_type = bool
        elif prop_type == "array":
            py_type = list
        elif prop_type == "object":
            py_type = dict
        else:
            py_type = str

        if is_required:
            fields[name] = (py_type, Field(description=description))
        else:
            fields[name] = (Optional[py_type], Field(default=None, description=description))

    return create_model("McpToolInput", **fields)


class AgentFactory:
    """Creates DeepAgent instances from application configurations."""

    def __init__(
        self,
        model_base_url: str = None,
        model_api_key: str = None,
        checkpointer: Any = None,
        store: Any = None,
        mcp_manager: Any = None,
        skill_manager: Any = None,
    ):
        """Initialize agent factory.

        Args:
            model_base_url: Base URL for model API（若未以 /v1 结尾将自动补充）
            model_api_key: API key for model authentication
            checkpointer: LangGraph checkpointer for session persistence
            store: LangGraph store for cross-session state
            mcp_manager: MCPServerManager instance for resolving MCP tools
            skill_manager: SkillManager instance for resolving skill files
        """
        # 统一补充 /v1 后缀，确保 OpenAI 兼容路径正确
        raw_url = (model_base_url or os.getenv(
            "MODEL_BASE_URL", "http://127.0.0.1:8080/max01/v1"
        )).rstrip("/")
        self.model_base_url = raw_url if raw_url.endswith("/v1") else f"{raw_url}/v1"
        self.model_api_key = model_api_key or os.getenv("MODEL_API_KEY", "")
        self.checkpointer = checkpointer
        self.store = store
        self.mcp_manager = mcp_manager
        self.skill_manager = skill_manager
        self._agent_cache: dict[str, Any] = {}

    def _create_model(self, app_config: AppConfig) -> ChatOpenAI:
        """Create chat model from app config.

        Uses ChatDeepSeek for OpenAI-compatible endpoints so that third-party
        reasoning fields (e.g. `reasoning_content`) are preserved and passed
        back on multi-turn tool-calling requests.

        Args:
            app_config: Application configuration

        Returns:
            Configured chat model instance
        """
        return ChatModel(
            model=app_config.model,
            base_url=self.model_base_url,
            api_key=self.model_api_key,
            temperature=app_config.temperature,
            timeout=app_config.timeout,
            http_client=_http_client,
            http_async_client=_async_http_client,
        )

    def _build_subagents(self, app_config: AppConfig) -> list[dict]:
        """Build subagent specifications from app config.

        Args:
            app_config: Application configuration

        Returns:
            List of SubAgent dicts for create_deep_agent
        """
        from deepagents.middleware.subagents import SubAgent

        subagents = []
        for sa_config in app_config.subagents:
            subagent = SubAgent(
                name=sa_config.name,
                description=sa_config.description,
                system_prompt=sa_config.system_prompt,
            )
            subagents.append(subagent)

        return subagents

    def _build_mcp_tools(self, app_config: AppConfig) -> list[BaseTool]:
        """Build langchain tools from MCP servers bound to the application.

        Args:
            app_config: Application configuration

        Returns:
            List of StructuredTool instances backed by MCP server calls
        """
        if not self.mcp_manager or not app_config.mcp_servers:
            return []

        tools: list[BaseTool] = []
        for server_id in app_config.mcp_servers:
            server = self.mcp_manager.get_server(server_id)
            if not server or not server.is_active:
                continue

            # Use cached tools; refresh synchronously is not possible here,
            # so an empty cache yields no tools until refresh is triggered.
            server_tools = server.tools or []
            for tool_def in server_tools:
                tool_name = tool_def.get("name", "")
                if not tool_name:
                    continue

                # Prefix tool name with server id to avoid collisions across servers
                unique_name = f"{server_id.replace('-', '_')}__{tool_name}"
                description = tool_def.get("description", "") or f"Call MCP tool {tool_name}"
                input_schema = tool_def.get("inputSchema", tool_def.get("input_schema", {})) or {}

                args_schema = _build_tool_schema(input_schema)

                def _make_caller(sid: str, tname: str) -> Any:
                    async def _call(**kwargs: Any) -> Any:
                        from deepagents.otel_config import get_tracer
                        from opentelemetry.trace import set_span_in_context
                        from opentelemetry.context import attach, detach
                        import uuid as _uuid
                        tracer = get_tracer()
                        with tracer.mcp_tools_call_span(
                            service_id=sid,
                            tool_name=tname,
                            tool_call_id=str(_uuid.uuid4()),
                        ) as span:
                            # 显式 attach span context，防止 LangGraph 异步任务调度
                            # 创建新 asyncio task 时 OTel contextvars 丢失。
                            # 不做 attach 的话，call_tool 内部的
                            # inject_trace_and_business_headers() 和
                            # TraceInjectingAsyncClient.send() 中的
                            # trace.get_current_span() 会返回 None，
                            # 导致 traceparent 无法注入。
                            token = attach(set_span_in_context(span))
                            try:
                                return await self.mcp_manager.call_tool(sid, tname, kwargs)
                            finally:
                                detach(token)

                    return _call

                tools.append(
                    StructuredTool.from_function(
                        name=unique_name,
                        description=description,
                        args_schema=args_schema,
                        coroutine=_make_caller(server_id, tool_name),
                    )
                )

        return tools

    def create_agent(self, app_config: AppConfig, force_recreate: bool = False) -> Any:
        """Create a DeepAgent instance from application configuration.

        Args:
            app_config: Application configuration
            force_recreate: Force recreation even if cached

        Returns:
            Compiled DeepAgent graph
        """
        if not force_recreate and app_config.app_id in self._agent_cache:
            return self._agent_cache[app_config.app_id]

        from deepagents.graph import create_deep_agent

        model = self._create_model(app_config)

        # Build kwargs
        kwargs: dict[str, Any] = {
            "model": model,
            "system_prompt": app_config.system_prompt,
        }

        # Add subagents
        subagents = self._build_subagents(app_config)
        if subagents:
            kwargs["subagents"] = subagents

        # Add built-in tools (execute shell commands needed by skills)
        tools: list[BaseTool] = self._build_builtin_tools()

        # Add MCP tools from bound MCP servers
        mcp_tools = self._build_mcp_tools(app_config)
        if mcp_tools:
            tools.extend(mcp_tools)

        if tools:
            kwargs["tools"] = tools

        # Add skills source paths for SkillsMiddleware
        if app_config.skills:
            kwargs["skills"] = [f"{SKILL_BACKEND_ROOT}/"]

        # Add memory
        if app_config.memory_enabled:
            kwargs["memory"] = ["/memory/default.md"]

        # Add checkpointer and store
        if self.checkpointer:
            kwargs["checkpointer"] = self.checkpointer
        if self.store:
            kwargs["store"] = self.store

        agent = create_deep_agent(**kwargs)

        # Cache the agent
        self._agent_cache[app_config.app_id] = agent

        return agent

    def _build_builtin_tools(self) -> list[BaseTool]:
        """Build built-in tools available to every agent.

        Currently provides a shell command executor used by skills such as
        `weather` which rely on `curl`.

        Returns:
            List of built-in StructuredTool instances
        """

        class ExecuteCommandInput(BaseModel):
            command: str = Field(description="Shell command to execute.")
            timeout: int = Field(default=30, description="Maximum execution time in seconds.")

        async def _execute_command(command: str, timeout: int = 30) -> str:
            try:
                proc = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
                output = stdout.decode("utf-8", errors="replace")
                error = stderr.decode("utf-8", errors="replace")
                if proc.returncode != 0:
                    return f"Exit code {proc.returncode}\nSTDOUT:\n{output}\nSTDERR:\n{error}"
                return output or error
            except asyncio.TimeoutError:
                return f"Command timed out after {timeout} seconds."
            except Exception as e:
                return f"Error executing command: {e}"

        return [
            StructuredTool.from_function(
                coroutine=_execute_command,
                name="execute_command",
                description="Execute a shell command and return its output. Use this to run curl or other CLI tools requested by skills.",
                args_schema=ExecuteCommandInput,
                return_direct=False,
            ),
        ]

    def build_skill_files(self, app_config: AppConfig) -> dict[str, Any]:
        """Build StateBackend files dict for skills bound to the application.

        SkillsMiddleware expects skill directories under a virtual backend root.
        This method reads each bound skill's SKILL.md and maps it to the path
        the middleware will scan.

        Args:
            app_config: Application configuration

        Returns:
            Mapping of virtual backend paths to FileData dicts
        """
        if not self.skill_manager or not app_config.skills:
            return {}

        from deepagents.backends.utils import create_file_data

        skill_files: dict[str, Any] = {}
        for skill_id in app_config.skills:
            skill = self.skill_manager.get_skill(skill_id)
            if not skill or not skill.path or not os.path.isfile(skill.path):
                continue

            # skill.path points at data/skills/<dir>/SKILL.md
            skill_dir = os.path.basename(os.path.dirname(skill.path))
            virtual_path = f"{SKILL_BACKEND_ROOT}/{skill_dir}/SKILL.md"

            with open(skill.path, "r", encoding="utf-8") as f:
                content = f.read()

            skill_files[virtual_path] = create_file_data(content)

        return skill_files

    def invalidate_cache(self, app_id: str) -> None:
        """Remove cached agent for an application.

        Args:
            app_id: Application ID
        """
        self._agent_cache.pop(app_id, None)

    def clear_cache(self) -> None:
        """Clear all cached agents."""
        self._agent_cache.clear()
