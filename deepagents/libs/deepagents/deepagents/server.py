"""DeepAgent Server - Main entry point for DeepAgent service.

This module provides the FastAPI server that exposes DeepAgent functionality
via REST API and MCP endpoints, with full OpenTelemetry tracing integration.
"""

import asyncio
import json
import logging
import os
import sys
import uuid
from contextlib import asynccontextmanager
from typing import Any, Optional

# Bypass HTTP proxy for localhost gateway connections
# Must be set before importing any HTTP client libraries
os.environ["NO_PROXY"] = "127.0.0.1,localhost"

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
import httpx

from .agent_factory import ChatModel

from deepagents.graph import create_deep_agent
from deepagents.otel_config import get_tracer, init_tracer, reinit_tracer, set_business_context
from deepagents.app_manager import AppManager
from deepagents.agent_factory import AgentFactory
from deepagents.session_manager import SessionManager
from deepagents.skill_manager import SkillManager
from deepagents.mcp_manager import MCPServerManager
from deepagents.config_manager import ConfigManager
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from deepagents.otel_config import TraceInjectingAsyncClient, TraceInjectingSyncClient

logger = logging.getLogger(__name__)


# 项目数据目录
# 优先级：DEEPAGENT_DATA_DIR 环境变量 > exe 同目录/data > 源码目录/data
# 确保无论打包成 exe 还是源码运行，数据都存在合理位置
def _resolve_data_dir() -> str:
    env_dir = os.environ.get("DEEPAGENT_DATA_DIR")
    if env_dir:
        return env_dir
    # PyInstaller 打包后 sys.frozen 存在，exe 在 sys.executable
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        return os.path.join(exe_dir, 'data')
    # 源码运行：基于 __file__ 计算
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(base, 'data')

DATA_DIR = _resolve_data_dir()

# exe 模式下首次启动时，将内嵌的初始数据文件复制到外部 data 目录
if getattr(sys, 'frozen', False):
    os.makedirs(DATA_DIR, exist_ok=True)
    _bundled_data = os.path.join(sys._MEIPASS, 'data')
    if os.path.isdir(_bundled_data):
        import shutil
        for _fname in os.listdir(_bundled_data):
            _dst = os.path.join(DATA_DIR, _fname)
            if not os.path.exists(_dst):
                shutil.copy2(os.path.join(_bundled_data, _fname), _dst)

# 前端静态文件目录（PyInstaller 打包后内嵌在 _MEIPASS）
def _resolve_static_dir() -> str:
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, 'frontend')
    # 源码运行：frontend-react/dist
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
    dist = os.path.join(base, 'frontend-react', 'dist')
    return dist if os.path.isdir(dist) else ""

# 共享的不走系统代理的 httpx 客户端，用于访问本地模型网关
# 使用 send() 重写而非 event_hooks，确保在 LangGraph 深层 async 调用链中
# traceparent 仍能正确注入（event_hooks 可能在 context 丢失时失效）
_model_http_client = TraceInjectingSyncClient(proxy=None)
_model_async_http_client = TraceInjectingAsyncClient(proxy=None)

# 配置管理器（从 data/config.json 加载，回退到环境变量）
config_manager = ConfigManager(storage_path=os.path.join(DATA_DIR, "config.json"))


class ChatRequest(BaseModel):
    """Chat completion request model."""
    model: str
    messages: list[dict[str, str]]
    stream: bool = False
    tools: Optional[list[dict]] = None
    session_id: Optional[str] = None  # Session ID for multi-turn conversation
    app_id: Optional[str] = None      # Application ID for app-specific config


class ChatResponse(BaseModel):
    """Chat completion response model."""
    id: str
    session_id: Optional[str] = None
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[dict]
    usage: dict


class MCPRequest(BaseModel):
    """MCP JSON-RPC request model."""
    jsonrpc: str = "2.0"
    method: str
    params: Optional[dict] = None
    id: Optional[int | str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Configure application logging level
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("deepagents").setLevel(logging.INFO)
    logging.getLogger("deepagent.trace").setLevel(logging.INFO)

    # 从配置管理器读取运行时配置
    otel_cfg = config_manager.get_otel_config()
    model_cfg = config_manager.get_model_config()

    # Startup
    print(f"Starting DeepAgent Server...")
    print(f"Model: {model_cfg.default_model} via {model_cfg.base_url}")
    print(f"OTEL: protocol={otel_cfg.export_protocol}, endpoint={otel_cfg.otlp_grpc_endpoint if otel_cfg.export_protocol == 'grpc' else otel_cfg.otlp_http_endpoint}, enabled={otel_cfg.enabled}")

    # Initialize tracer from config
    _init_tracer_from_config(otel_cfg)

    # Initialize managers
    global app_manager, agent_factory, session_manager, skill_manager, mcp_manager, checkpointer
    app_manager = AppManager(storage_path=os.path.join(DATA_DIR, "apps.json"))
    session_manager = SessionManager(db_path=os.path.join(DATA_DIR, "sessions.db"))
    skill_manager = SkillManager(storage_path=os.path.join(DATA_DIR, "skills.json"))
    mcp_manager = MCPServerManager(storage_path=os.path.join(DATA_DIR, "mcp_servers.json"))

    # Initialize checkpointer for session state persistence
    checkpointer_cm = AsyncSqliteSaver.from_conn_string(os.path.join(DATA_DIR, "checkpoints.db"))
    checkpointer = await checkpointer_cm.__aenter__()

    agent_factory = AgentFactory(
        model_base_url=model_cfg.base_url,
        model_api_key=model_cfg.api_key,
        checkpointer=checkpointer,
        mcp_manager=mcp_manager,
        skill_manager=skill_manager,
    )
    
    print("DeepAgent Server started successfully")
    
    try:
        yield
    finally:
        # Shutdown
        print("Shutting down DeepAgent Server...")
        await checkpointer_cm.__aexit__(None, None, None)


# Create FastAPI app
app = FastAPI(
    title="DeepAgent Server",
    description="DeepAgent service with AI Gateway integration",
    version="1.0.0",
    lifespan=lifespan,
)

# Global managers (initialized in lifespan)
app_manager: AppManager = None
agent_factory: AgentFactory = None
session_manager: SessionManager = None
skill_manager: SkillManager = None
mcp_manager: MCPServerManager = None


def _init_tracer_from_config(otel_cfg, reinit: bool = False) -> None:
    """根据 OTelConfig 初始化全局 Tracer。

    Args:
        otel_cfg: OTelConfig 配置对象
        reinit: 是否为热更新（先关闭旧 Provider 刷新待发送 Span）
    """
    endpoint = (
        otel_cfg.otlp_http_endpoint
        if otel_cfg.export_protocol == "http"
        else otel_cfg.otlp_grpc_endpoint
    )
    fn = reinit_tracer if reinit else init_tracer
    fn(
        service_name=otel_cfg.service_name,
        otlp_endpoint=endpoint,
        sampling_rate=otel_cfg.sampling_rate,
        export_protocol=otel_cfg.export_protocol,
        enabled=otel_cfg.enabled,
    )


# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "deepagent"}


# ============================================
# 前端静态文件托管（exe 模式下由后端直接 serve）
# ============================================
_STATIC_DIR = _resolve_static_dir()
if _STATIC_DIR and os.path.isdir(_STATIC_DIR):
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse

    # 挂载静态资源（JS/CSS/图片等）
    assets_dir = os.path.join(_STATIC_DIR, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


# ============================================
# System Configuration APIs
# ============================================

@app.get("/v1/config/otel")
async def get_otel_config():
    """获取 OTel 链路追踪配置。"""
    return config_manager.get_otel_config().model_dump()


@app.put("/v1/config/otel")
async def update_otel_config(request: Request):
    """更新 OTel 链路追踪配置，热更新 Tracer。"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    # 校验枚举字段
    protocol = body.get("export_protocol", "")
    if protocol and protocol not in ("grpc", "http"):
        raise HTTPException(
            status_code=400,
            detail="export_protocol must be 'grpc' or 'http'",
        )

    sampling_rate = body.get("sampling_rate")
    if sampling_rate is not None and not (0.0 <= float(sampling_rate) <= 1.0):
        raise HTTPException(
            status_code=400,
            detail="sampling_rate must be between 0.0 and 1.0",
        )

    updated = config_manager.update_otel_config(body)

    # 热更新 Tracer
    _init_tracer_from_config(updated, reinit=True)

    return updated.model_dump()


@app.get("/v1/config/model")
async def get_model_config():
    """获取模型接入配置。"""
    return config_manager.get_model_config().model_dump()


@app.put("/v1/config/model")
async def update_model_config(request: Request):
    """更新模型接入配置。"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    # 自动修正 URL 中常见的斜杠缺失（如 http:/ -> http://）
    base_url = body.get("base_url", "")
    if base_url:
        base_url = base_url.strip()
        for scheme in ("http://", "https://"):
            broken = scheme.replace("://", ":/")  # "http:/"
            if base_url.startswith(broken) and not base_url.startswith(scheme):
                base_url = scheme + base_url[len(broken):]
        base_url = base_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"
        body["base_url"] = base_url

    updated = config_manager.update_model_config(body)

    # 更新 AgentFactory 的模型配置
    if agent_factory:
        agent_factory.model_base_url = updated.base_url
        agent_factory.model_api_key = updated.api_key

    return updated.model_dump()


# ============================================
# Application Management APIs
# ============================================

@app.post("/v1/apps")
async def create_app(request: Request):
    """Create a new application."""
    try:
        body = await request.json()
        app_config = app_manager.create_app(
            name=body.get("name", "Unnamed App"),
            description=body.get("description", ""),
            system_prompt=body.get("system_prompt", "You are a helpful AI assistant."),
            model=body.get("model", config_manager.get_model_config().default_model),
            tools=body.get("tools", []),
            subagents=body.get("subagents", []),
            skills=body.get("skills", []),
            mcp_servers=body.get("mcp_servers", []),
            memory_enabled=body.get("memory_enabled", False),
            max_turns=body.get("max_turns", 50),
            temperature=body.get("temperature", 0.7),
            timeout=body.get("timeout", 120),
            metadata=body.get("metadata", {}),
        )
        return JSONResponse(
            content=app_config.model_dump(mode="json"),
            status_code=201,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/v1/apps")
async def list_apps(
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
):
    """List all applications."""
    apps = app_manager.list_apps(status=status, limit=limit, offset=offset)
    return {
        "total": len(apps),
        "apps": [app.model_dump(mode="json") for app in apps],
    }


@app.get("/v1/apps/{app_id}")
async def get_app(app_id: str):
    """Get application details."""
    app_config = app_manager.get_app(app_id)
    if not app_config:
        raise HTTPException(status_code=404, detail="Application not found")
    return app_config.model_dump(mode="json")


@app.put("/v1/apps/{app_id}")
async def update_app(app_id: str, request: Request):
    """Update application configuration."""
    try:
        body = await request.json()
        app_config = app_manager.update_app(app_id, **body)
        if not app_config:
            raise HTTPException(status_code=404, detail="Application not found")
        # Invalidate cached agent
        agent_factory.invalidate_cache(app_id)
        return app_config.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/v1/apps/{app_id}")
async def delete_app(app_id: str):
    """Delete application."""
    # 依赖检查：若应用下仍有会话，则禁止删除
    app_sessions = session_manager.list_sessions(app_id=app_id, limit=1000)
    if app_sessions:
        raise HTTPException(
            status_code=409,
            detail=f"应用下存在 {len(app_sessions)} 个会话，请先删除所有会话后再删除应用",
        )
    success = app_manager.delete_app(app_id)
    if not success:
        raise HTTPException(status_code=404, detail="Application not found")
    agent_factory.invalidate_cache(app_id)
    return {"status": "deleted", "app_id": app_id}


@app.post("/v1/apps/{app_id}/activate")
async def activate_app(app_id: str):
    """Activate application."""
    app_config = app_manager.activate_app(app_id)
    if not app_config:
        raise HTTPException(status_code=404, detail="Application not found")
    return app_config.model_dump(mode="json")


@app.post("/v1/apps/{app_id}/deactivate")
async def deactivate_app(app_id: str):
    """Deactivate application."""
    app_config = app_manager.deactivate_app(app_id)
    if not app_config:
        raise HTTPException(status_code=404, detail="Application not found")
    return app_config.model_dump(mode="json")


# ============================================
# Session Management APIs
# ============================================

@app.post("/v1/sessions")
async def create_session(request: Request):
    """Create a new session."""
    try:
        body = await request.json()
        session = session_manager.create_session(
            app_id=body.get("app_id", "default"),
            user_id=body.get("user_id", ""),
            title=body.get("title", ""),
            metadata=body.get("metadata", {}),
        )
        return JSONResponse(
            content=session.model_dump(mode="json"),
            status_code=201,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/v1/sessions")
async def list_sessions(
    user_id: Optional[str] = None,
    app_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
):
    """List sessions with optional filtering."""
    sessions = session_manager.list_sessions(
        user_id=user_id,
        app_id=app_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return {
        "total": len(sessions),
        "sessions": [session.model_dump(mode="json") for session in sessions],
    }


@app.get("/v1/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session details."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.model_dump(mode="json")


@app.delete("/v1/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete session."""
    success = session_manager.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted", "session_id": session_id}


@app.get("/v1/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: str,
    limit: int = 50,
    order: str = "asc",
):
    """Get messages for a session."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    messages = session_manager.get_messages(session_id, limit=limit, order=order)
    return {
        "session_id": session_id,
        "total": len(messages),
        "messages": [msg.model_dump(mode="json") for msg in messages],
    }


@app.post("/v1/sessions/{session_id}/archive")
async def archive_session(session_id: str):
    """Archive session."""
    session = session_manager.archive_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.model_dump(mode="json")


# ============================================
# Skill Management APIs
# ============================================

@app.post("/v1/skills")
async def create_skill(request: Request):
    """Create a new skill."""
    try:
        body = await request.json()
        skill = skill_manager.create_skill(
            name=body.get("name", "Unnamed Skill"),
            description=body.get("description", ""),
            path=body.get("path", ""),
            allowed_tools=body.get("allowed_tools", []),
            metadata=body.get("metadata", {}),
        )
        return JSONResponse(
            content=skill.model_dump(mode="json"),
            status_code=201,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/v1/skills/upload")
async def upload_skill(request: Request):
    """Upload a skill offline package (zip) and register it."""
    try:
        import shutil
        import tempfile
        import zipfile

        from .skill_manager import SkillConfig

        form = await request.form()
        file = form.get("file")
        if not file or not hasattr(file, "filename"):
            raise HTTPException(status_code=400, detail="No file uploaded")

        # Read uploaded zip into temp file
        content = await file.read()
        skill_id = f"skill_{uuid.uuid4().hex[:8]}"
        extract_dir = os.path.join(DATA_DIR, "skills", skill_id)
        os.makedirs(extract_dir, exist_ok=True)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            with zipfile.ZipFile(tmp_path, "r") as zf:
                zf.extractall(extract_dir)
        finally:
            os.unlink(tmp_path)

        # Locate SKILL.md
        skill_md_path = None
        for root, _, files in os.walk(extract_dir):
            if "SKILL.md" in files:
                skill_md_path = os.path.join(root, "SKILL.md")
                break

        if not skill_md_path:
            shutil.rmtree(extract_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail="SKILL.md not found in uploaded package")

        # Parse YAML frontmatter
        with open(skill_md_path, "r", encoding="utf-8") as f:
            raw = f.read()

        name = ""
        description = ""
        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) >= 3:
                try:
                    import yaml
                    frontmatter = yaml.safe_load(parts[1])
                    if isinstance(frontmatter, dict):
                        name = frontmatter.get("name", "")
                        description = frontmatter.get("description", "")
                except Exception:
                    pass

        if not name:
            name = os.path.splitext(file.filename)[0]

        skill = skill_manager.create_skill(
            name=name,
            description=description,
            path=skill_md_path,
            allowed_tools=[],
            metadata={"package": file.filename, "extracted_to": extract_dir},
        )
        return JSONResponse(
            content=skill.model_dump(mode="json"),
            status_code=201,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/v1/skills")
async def list_skills(
    limit: int = 50,
    offset: int = 0,
):
    """List all skills."""
    skills = skill_manager.list_skills(limit=limit, offset=offset)
    return {
        "total": len(skills),
        "skills": [skill.model_dump(mode="json") for skill in skills],
    }


@app.get("/v1/skills/{skill_id}")
async def get_skill(skill_id: str):
    """Get skill details."""
    skill = skill_manager.get_skill(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return skill.model_dump(mode="json")


@app.put("/v1/skills/{skill_id}")
async def update_skill(skill_id: str, request: Request):
    """Update skill configuration."""
    try:
        body = await request.json()
        skill = skill_manager.update_skill(skill_id, **body)
        if not skill:
            raise HTTPException(status_code=404, detail="Skill not found")
        return skill.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/v1/skills/{skill_id}")
async def delete_skill(skill_id: str):
    """Delete skill."""
    success = skill_manager.delete_skill(skill_id)
    if not success:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"status": "deleted", "skill_id": skill_id}


# ============================================
# MCP Server Management APIs
# ============================================

@app.post("/v1/mcp-servers")
async def create_mcp_server(request: Request):
    """Create a new MCP server configuration."""
    try:
        body = await request.json()
        server = mcp_manager.create_server(
            name=body.get("name", "Unnamed MCP Server"),
            description=body.get("description", ""),
            type=body.get("type", "http"),
            base_url=body.get("base_url", ""),
            command=body.get("command", ""),
            args=body.get("args", []),
            env=body.get("env", {}),
            headers=body.get("headers", {}),
            timeout=body.get("timeout", 60),
            night_mode=body.get("night_mode", False),
            advanced=body.get("advanced", {}),
            is_active=body.get("is_active", True),
            metadata=body.get("metadata", {}),
        )
        return JSONResponse(
            content=server.model_dump(mode="json"),
            status_code=201,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/v1/mcp-servers")
async def list_mcp_servers(
    limit: int = 50,
    offset: int = 0,
):
    """List all MCP server configurations."""
    servers = mcp_manager.list_servers(limit=limit, offset=offset)
    return {
        "total": len(servers),
        "servers": [server.model_dump(mode="json") for server in servers],
    }


@app.get("/v1/mcp-servers/{server_id}")
async def get_mcp_server(server_id: str):
    """Get MCP server configuration."""
    server = mcp_manager.get_server(server_id)
    if not server:
        raise HTTPException(status_code=404, detail="MCP server not found")
    return server.model_dump(mode="json")


@app.put("/v1/mcp-servers/{server_id}")
async def update_mcp_server(server_id: str, request: Request):
    """Update MCP server configuration."""
    try:
        body = await request.json()
        server = mcp_manager.update_server(server_id, **body)
        if not server:
            raise HTTPException(status_code=404, detail="MCP server not found")
        return server.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/v1/mcp-servers/{server_id}")
async def delete_mcp_server(server_id: str):
    """Delete MCP server configuration."""
    success = mcp_manager.delete_server(server_id)
    if not success:
        raise HTTPException(status_code=404, detail="MCP server not found")
    return {"status": "deleted", "server_id": server_id}


@app.post("/v1/mcp-servers/{server_id}/tools")
async def refresh_mcp_server_tools(server_id: str, http_request: Request):
    """Refresh tools list from an MCP server."""
    import traceback

    tracer = get_tracer()

    # Extract trace context for outbound MCP calls
    trace_headers = {
        "traceparent": http_request.headers.get("traceparent", ""),
        "tracestate": http_request.headers.get("tracestate", ""),
    }
    parent_context = tracer.extract_context(trace_headers)

    # Set business context so TraceInjectingAsyncClient injects X-Agent-* headers
    agent_run_id = http_request.headers.get("X-Agent-Run-Id", str(uuid.uuid4()))
    agent_platform = http_request.headers.get("X-Agent-Platform", "deepagent")
    app_id = http_request.headers.get("X-Agent-Application-Id", "default")
    set_business_context(run_id=agent_run_id, platform=agent_platform, app_id=app_id)

    # Use the actual server protocol for tracing instead of hardcoded value
    server = mcp_manager.get_server(server_id)
    server_protocol = server.type if server else "mcp"

    with tracer.mcp_tools_list_span(
        service_id=server_id,
        protocol=server_protocol,
        catalog_version="v1",
        parent_context=parent_context,
    ):
        try:
            tools = await mcp_manager.fetch_tools(server_id)
            return {"server_id": server_id, "tools": tools}
        except HTTPException:
            raise
        except Exception as e:
            logger.exception("Failed to refresh MCP tools for %s", server_id)
            detail = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
            raise HTTPException(status_code=400, detail=detail)


@app.post("/v1/chat/completions")
async def chat_completions(request: ChatRequest, http_request: Request):
    """OpenAI-compatible chat completions endpoint.
    
    This endpoint integrates with AI Gateway for model routing and tracing.
    Supports multi-turn conversation via session_id and app-specific config via app_id.
    """
    tracer = get_tracer()
    
    # Extract trace context from headers
    trace_headers = {
        "traceparent": http_request.headers.get("traceparent", ""),
        "tracestate": http_request.headers.get("tracestate", ""),
    }
    parent_context = tracer.extract_context(trace_headers)
    
    # Extract business headers
    agent_run_id = http_request.headers.get("X-Agent-Run-Id", str(uuid.uuid4()))
    agent_platform = http_request.headers.get("X-Agent-Platform", "deepagent")
    app_id = request.app_id or http_request.headers.get("X-Agent-Application-Id", "default")

    # Set business context for outbound httpx calls (traceparent + X-Agent-* headers)
    set_business_context(run_id=agent_run_id, platform=agent_platform, app_id=app_id)

    # Generate request ID
    request_id = str(uuid.uuid4())
    
    # Create agent run span
    with tracer.agent_run_span(
        run_id=agent_run_id,
        platform=agent_platform,
        application_id=app_id,
        agent_id="deepagent-main",
        tenant_id="default",
        parent_context=parent_context,
    ) as run_span:
        try:
            # Bypass HTTP proxy for localhost gateway by setting NO_PROXY
            os.environ["NO_PROXY"] = "127.0.0.1,localhost"
            
            # Get app config if app_id is provided
            app_config = None
            if app_id and app_id != "default":
                app_config = app_manager.get_app(app_id)
                if not app_config:
                    raise HTTPException(status_code=404, detail=f"Application {app_id} not found")
                if app_config.status != "active":
                    raise HTTPException(status_code=400, detail=f"Application {app_id} is not active")
            
            # Get or create session for multi-turn conversation
            session_id = request.session_id
            if session_id:
                session = session_manager.get_session(session_id)
                if not session:
                    raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
                # Load conversation history
                history_messages = session_manager.get_messages(session_id, limit=50, order="asc")
            else:
                # Create new session if app_id is provided
                if app_id and app_id != "default":
                    session = session_manager.create_session(app_id=app_id, user_id="")
                    session_id = session.session_id
                history_messages = []
            
            # Create model instance (复用共享的禁用代理 httpx 客户端访问本地网关)
            model_name = app_config.model if app_config else request.model
            _model_cfg = config_manager.get_model_config()
            model = ChatModel(
                model=model_name,
                base_url=_model_cfg.base_url,
                api_key=_model_cfg.api_key,
                timeout=60,
                http_client=_model_http_client,
                http_async_client=_model_async_http_client,
            )
            
            # Create DeepAgent instance with app config
            if app_config:
                agent = agent_factory.create_agent(app_config, force_recreate=True)
                system_prompt = app_config.system_prompt
                # Diagnostic: log tool binding status
                _tool_names = []
                try:
                    for t in agent.get_tools():
                        _tool_names.append(t.name)
                except Exception:
                    pass
                logger.info("Agent created: app_id=%s tools=%s", app_id, _tool_names)
            else:
                agent = create_deep_agent(
                    model=model,
                    system_prompt="You are a helpful AI assistant.",
                )
                system_prompt = "You are a helpful AI assistant."
            
            # Build messages list with history
            messages = []
            # Add history messages
            for msg in history_messages:
                if msg.role == "user":
                    messages.append(HumanMessage(content=msg.content))
                elif msg.role == "assistant":
                    from langchain_core.messages import AIMessage
                    messages.append(AIMessage(content=msg.content))
            
            # Add current user message
            user_message = None
            for msg in request.messages:
                if msg["role"] == "user":
                    messages.append(HumanMessage(content=msg["content"]))
                    user_message = msg["content"]
            
            # Save user message to session
            if session_id and user_message:
                session_manager.add_message(session_id, "user", user_message)
            
            # Prepare config for checkpointer
            config = {"configurable": {"thread_id": session_id or request_id}}

            # Pre-load bound skill files into StateBackend so SkillsMiddleware
            # can discover and expose them in the system prompt.
            skill_files = agent_factory.build_skill_files(app_config) if app_config else {}
            agent_input = {"messages": messages, "files": skill_files} if skill_files else {"messages": messages}
            
            # Create gen_ai.chat span for model invocation
            with tracer.gen_ai_chat_span(
                model=model_name,
                provider="ai-gateway",
                route_id="default-route",
            ) as chat_span:
                # Handle streaming response
                if request.stream:
                    # Capture the OTel context (with active agent.run +
                    # gen_ai.chat spans) before the with blocks exit.
                    # FastAPI consumes the generator AFTER these with blocks
                    # have exited, so without re-attaching the context,
                    # trace.get_current_span() returns None inside the
                    # generator, and traceparent cannot be injected into
                    # MCP tool call HTTP requests.
                    from opentelemetry.context import get_current, attach, detach
                    captured_otel_context = get_current()

                    async def generate_sse():
                        """Generate SSE stream for streaming response."""
                        token = attach(captured_otel_context)
                        try:
                            full_content = ""
                            full_reasoning = ""
                            chunk_id = 0

                            # Use astream_events to get real token-level streaming
                            # including reasoning_content from thinking-mode models.
                            async for event in agent.astream_events(
                                agent_input,
                                config=config,
                                version="v2",
                            ):
                                if event["event"] != "on_chat_model_stream":
                                    continue
                                
                                data = event.get("data", {})
                                chunk = data.get("chunk")
                                if not chunk:
                                    continue
                                
                                delta: dict[str, Any] = {}
                                content = getattr(chunk, "content", "") or ""
                                if content:
                                    full_content += content
                                    delta["content"] = content
                                
                                reasoning = getattr(chunk, "additional_kwargs", {}).get("reasoning_content", "")
                                if reasoning:
                                    full_reasoning += reasoning
                                    delta["reasoning_content"] = reasoning
                                
                                if not delta:
                                    continue
                                
                                sse_data = {
                                    "id": request_id,
                                    "object": "chat.completion.chunk",
                                    "created": int(asyncio.get_event_loop().time()),
                                    "model": model_name,
                                    "choices": [
                                        {
                                            "index": chunk_id,
                                            "delta": delta,
                                            "finish_reason": None,
                                        }
                                    ],
                                }
                                yield f"data: {json.dumps(sse_data)}\n\n"
                                chunk_id += 1
                            
                            # Send final chunk with finish_reason
                            final_chunk = {
                                "id": request_id,
                                "object": "chat.completion.chunk",
                                "created": int(asyncio.get_event_loop().time()),
                                "model": model_name,
                                "choices": [
                                    {
                                        "index": chunk_id,
                                        "delta": {},
                                        "finish_reason": "stop",
                                    }
                                ],
                            }
                            yield f"data: {json.dumps(final_chunk)}\n\n"
                            yield "data: [DONE]\n\n"
                            
                            # Save assistant message to session
                            if session_id and full_content:
                                session_manager.add_message(session_id, "assistant", full_content)
                                
                        except Exception as e:
                            # Send error chunk
                            error_chunk = {
                                "error": {
                                    "message": str(e),
                                    "type": "server_error",
                                }
                            }
                            yield f"data: {json.dumps(error_chunk)}\n\n"
                        finally:
                            detach(token)

                    # Return streaming response
                    headers = {
                        "X-Request-Id": request_id,
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                    }
                    return StreamingResponse(
                        generate_sse(),
                        media_type="text/event-stream",
                        headers=headers,
                    )
                
                # Non-streaming response
                # Invoke agent with checkpointer config
                result = await agent.ainvoke(agent_input, config=config)

                # Token/cost 由网关侧 higress.ai.route span 统一记录，
                # DeepAgent 不重复统计，避免按 Trace ID 聚合时成本翻倍。
            
            # Extract assistant response
            assistant_content = result["messages"][-1].content if result["messages"] else ""
            
            # Save assistant message to session
            if session_id and assistant_content:
                session_manager.add_message(session_id, "assistant", assistant_content)
            
            # Build response
            response = {
                "id": request_id,
                "session_id": session_id,
                "object": "chat.completion",
                "created": int(asyncio.get_event_loop().time()),
                "model": model_name,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": assistant_content,
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                },
            }
            
            # Add trace headers to response
            headers = {
                "X-Request-Id": request_id,
            }
            
            # Inject trace context
            tracer.inject_context(headers)
            
            return JSONResponse(content=response, headers=headers)
            
        except HTTPException:
            raise
        except Exception as e:
            import traceback
            traceback.print_exc()
            run_span.set_attribute("error", True)
            run_span.set_attribute("error.message", str(e))
            raise HTTPException(status_code=500, detail=str(e))


@app.post("/mcp")
async def mcp_endpoint(request: MCPRequest, http_request: Request):
    """MCP endpoint for tool discovery and invocation.
    
    This endpoint implements MCP Streamable HTTP protocol for tool calls
    via AI Gateway.
    """
    tracer = get_tracer()

    # Extract trace context
    trace_headers = {
        "traceparent": http_request.headers.get("traceparent", ""),
        "tracestate": http_request.headers.get("tracestate", ""),
    }
    parent_context = tracer.extract_context(trace_headers)

    # Extract business headers and set contextvars for outbound httpx calls
    # (TraceInjectingAsyncClient reads these to inject X-Agent-* headers)
    agent_run_id = http_request.headers.get("X-Agent-Run-Id", str(uuid.uuid4()))
    agent_platform = http_request.headers.get("X-Agent-Platform", "deepagent")
    app_id = http_request.headers.get("X-Agent-Application-Id", "default")
    set_business_context(run_id=agent_run_id, platform=agent_platform, app_id=app_id)
    
    if request.method == "initialize":
        # MCP initialization
        return {
            "jsonrpc": "2.0",
            "id": request.id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": True}
                },
                "serverInfo": {
                    "name": "deepagent-mcp",
                    "version": "1.0.0"
                }
            }
        }
    
    elif request.method == "tools/list":
        # List available tools for a configured server
        server_id = request.params.get("server_id", "") if request.params else ""
        with tracer.mcp_tools_list_span(
            service_id=server_id or "default",
            protocol="streamableHttp",
            catalog_version="v1",
            parent_context=parent_context,
        ) as list_span:
            try:
                tools = await mcp_manager.fetch_tools(server_id)
                return {
                    "jsonrpc": "2.0",
                    "id": request.id,
                    "result": {"tools": tools}
                }
            except Exception as e:
                list_span.set_attribute("error", True)
                list_span.set_attribute("error.message", str(e))
                return {
                    "jsonrpc": "2.0",
                    "id": request.id,
                    "error": {
                        "code": -32000,
                        "message": str(e)
                    }
                }
    
    elif request.method == "tools/call":
        # Call a tool via configured MCP server
        server_id = request.params.get("server_id", "") if request.params else ""
        tool_name = request.params.get("name", "") if request.params else ""
        tool_args = request.params.get("arguments", {}) if request.params else {}
        tool_call_id = str(uuid.uuid4())
        
        with tracer.mcp_tools_call_span(
            service_id=server_id or "default",
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            policy_decision="allow",
            parent_context=parent_context,
        ) as call_span:
            try:
                server = mcp_manager.get_server(server_id)
                if not server:
                    raise ValueError(f"MCP server {server_id} not found")
                
                base_url = server.base_url.rstrip("/")
                if not base_url:
                    raise ValueError(f"MCP server {server_id} has no base_url")
                
                async with httpx.AsyncClient(proxy=None, timeout=server.timeout) as client:
                    headers = {"Content-Type": "application/json"}
                    headers.update(server.headers)
                    payload = {
                        "jsonrpc": "2.0",
                        "method": "tools/call",
                        "params": {
                            "name": tool_name,
                            "arguments": tool_args,
                        },
                        "id": 2,
                    }
                    response = await client.post(base_url, json=payload, headers=headers)
                    response.raise_for_status()
                    data = response.json()
                
                call_span.set_attribute("tool.status", "success")
                return {
                    "jsonrpc": "2.0",
                    "id": request.id,
                    "result": data.get("result", {})
                }
                
            except Exception as e:
                call_span.set_attribute("error", True)
                call_span.set_attribute("error.message", str(e))
                
                return {
                    "jsonrpc": "2.0",
                    "id": request.id,
                    "error": {
                        "code": -32000,
                        "message": str(e)
                    }
                }
    
    else:
        return {
            "jsonrpc": "2.0",
            "id": request.id,
            "error": {
                "code": -32601,
                "message": f"Method {request.method} not found"
            }
        }


# ============================================
# SPA 路由回退（必须放在所有 API 路由之后）
# 所有非 API 的 GET 请求返回 index.html，让前端路由处理
# ============================================
if _STATIC_DIR and os.path.isdir(_STATIC_DIR):
    from fastapi.responses import FileResponse as _FileResponse

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = os.path.join(_STATIC_DIR, full_path)
        if full_path and os.path.isfile(file_path):
            return _FileResponse(file_path)
        return _FileResponse(os.path.join(_STATIC_DIR, "index.html"))


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("AGENT_API_PORT", "18800"))
    uvicorn.run(
        "deepagents.server:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )
