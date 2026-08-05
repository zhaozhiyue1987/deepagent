"""DeepAgent Server - Main entry point for DeepAgent service.

This module provides the FastAPI server that exposes DeepAgent functionality
via REST API and MCP endpoints, with full OpenTelemetry tracing integration.
"""

import asyncio
import json
import os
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
from deepagents.otel_config import get_tracer, init_tracer
from deepagents.app_manager import AppManager
from deepagents.agent_factory import AgentFactory
from deepagents.session_manager import SessionManager
from deepagents.skill_manager import SkillManager
from deepagents.mcp_manager import MCPServerManager
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver


# Configuration
# 模型接入默认配置：自动补充 /v1 后缀，确保 OpenAI 兼容路径正确
_raw_model_base_url = os.getenv("MODEL_BASE_URL", "http://127.0.0.1:8080/max01/v1").rstrip("/")
MODEL_BASE_URL = _raw_model_base_url if _raw_model_base_url.endswith("/v1") else f"{_raw_model_base_url}/v1"
MODEL_API_KEY = os.getenv("MODEL_API_KEY", "dzyxwyk1234123124")
MODEL_NAME = os.getenv("MODEL_NAME", "max01")

# 共享的不走系统代理的 httpx 客户端，用于访问本地模型网关
# 所有模型接入统一复用，避免每次请求新建连接池
_model_http_client = httpx.Client(proxy=None)
_model_async_http_client = httpx.AsyncClient(proxy=None)
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8080/mcp-servers/12306http")
OTEL_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "deepagent")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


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
    # Startup
    print(f"Starting DeepAgent Server...")
    print(f"Model: {MODEL_NAME} via {MODEL_BASE_URL}")
    print(f"MCP Gateway: {MCP_GATEWAY_URL}")
    print(f"OTEL Endpoint: {OTEL_ENDPOINT}")
    
    # Initialize tracer
    init_tracer(
        service_name=SERVICE_NAME,
        otlp_endpoint=OTEL_ENDPOINT,
        sampling_rate=1.0,
    )
    
    # Initialize managers
    global app_manager, agent_factory, session_manager, skill_manager, mcp_manager, checkpointer
    app_manager = AppManager(storage_path="data/apps.json")
    session_manager = SessionManager(db_path="data/sessions.db")
    skill_manager = SkillManager(storage_path="data/skills.json")
    mcp_manager = MCPServerManager(storage_path="data/mcp_servers.json")

    # Initialize checkpointer for session state persistence
    checkpointer_cm = AsyncSqliteSaver.from_conn_string("data/checkpoints.db")
    checkpointer = await checkpointer_cm.__aenter__()

    agent_factory = AgentFactory(
        model_base_url=MODEL_BASE_URL,
        model_api_key=MODEL_API_KEY,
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
            model=body.get("model", MODEL_NAME),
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
        extract_dir = os.path.join("data", "skills", skill_id)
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
async def refresh_mcp_server_tools(server_id: str):
    """Refresh tools list from an MCP server."""
    try:
        tools = await mcp_manager.fetch_tools(server_id)
        return {"server_id": server_id, "tools": tools}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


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
            model = ChatModel(
                model=model_name,
                base_url=MODEL_BASE_URL,
                api_key=MODEL_API_KEY,
                timeout=60,
                http_client=_model_http_client,
                http_async_client=_model_async_http_client,
            )
            
            # Create DeepAgent instance with app config
            if app_config:
                agent = agent_factory.create_agent(app_config)
                system_prompt = app_config.system_prompt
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
                    async def generate_sse():
                        """Generate SSE stream for streaming response."""
                        full_content = ""
                        chunk_id = 0
                        
                        try:
                            # Stream agent response with checkpointer
                            async for chunk in agent.astream(agent_input, config=config):
                                if "messages" in chunk:
                                    for msg in chunk["messages"]:
                                        if hasattr(msg, "content") and msg.content:
                                            content = msg.content
                                            full_content += content
                                            
                                            # Create SSE chunk
                                            sse_data = {
                                                "id": request_id,
                                                "object": "chat.completion.chunk",
                                                "created": int(asyncio.get_event_loop().time()),
                                                "model": model_name,
                                                "choices": [
                                                    {
                                                        "index": chunk_id,
                                                        "delta": {
                                                            "content": content,
                                                        },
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
                
                # Record token usage (mock for now)
                chat_span.set_attribute("token.input", 100)
                chat_span.set_attribute("token.output", 50)
                chat_span.set_attribute("cost.amount", 0.001)
            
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
                    "prompt_tokens": 100,
                    "completion_tokens": 50,
                    "total_tokens": 150,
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
    
    # Extract business headers
    agent_run_id = http_request.headers.get("X-Agent-Run-Id", str(uuid.uuid4()))
    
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


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("AGENT_API_PORT", "18800"))
    uvicorn.run(
        "deepagents.server:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        log_level=LOG_LEVEL.lower(),
    )
