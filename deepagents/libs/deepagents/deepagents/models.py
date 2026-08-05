"""Data models for DeepAgent extension.

This module defines the data models for application management,
session management, and message handling.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class SubAgentConfig(BaseModel):
    """Subagent configuration."""
    name: str = Field(..., description="Unique identifier for the subagent")
    description: str = Field(..., description="What this subagent does")
    system_prompt: str = Field(..., description="Instructions for the subagent")
    tools: list[str] = Field(default_factory=list, description="Tools the subagent can use")
    model: str = Field(default="", description="Model override (empty inherits from parent)")


class AppConfig(BaseModel):
    """Application configuration."""
    app_id: str = Field(..., description="Unique application identifier")
    name: str = Field(..., description="Application name")
    description: str = Field(default="", description="Application description")
    system_prompt: str = Field(default="You are a helpful AI assistant.", description="System prompt")
    model: str = Field(default="max01", description="Model name")
    tools: list[str] = Field(default_factory=list, description="Enabled tools")
    subagents: list[SubAgentConfig] = Field(default_factory=list, description="Subagent configurations")
    skills: list[str] = Field(default_factory=list, description="Skill file paths or skill ids")
    mcp_servers: list[str] = Field(default_factory=list, description="Bound MCP server ids")
    memory_enabled: bool = Field(default=False, description="Enable memory")
    max_turns: int = Field(default=50, description="Maximum conversation turns")
    temperature: float = Field(default=0.7, description="Model temperature")
    timeout: int = Field(default=120, description="Timeout in seconds")
    status: str = Field(default="created", description="Status: created/active/inactive")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Extension metadata")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last update timestamp")


class Session(BaseModel):
    """Session model."""
    session_id: str = Field(..., description="Unique session identifier")
    app_id: str = Field(..., description="Associated application ID")
    user_id: str = Field(default="", description="User identifier")
    title: str = Field(default="", description="Session title")
    status: str = Field(default="active", description="Status: active/archived/deleted")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last update timestamp")
    message_count: int = Field(default=0, description="Number of messages")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Extension metadata")


class Message(BaseModel):
    """Message model."""
    role: str = Field(..., description="Role: user/assistant/system/tool")
    content: str = Field(..., description="Message content")
    tool_calls: list[dict[str, Any]] = Field(default_factory=list, description="Tool calls (assistant)")
    tool_call_id: str = Field(default="", description="Tool call ID (tool)")
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp")
    token_count: int = Field(default=0, description="Token consumption")


class ChatRequest(BaseModel):
    """Chat completion request."""
    model: str = Field(..., description="Model name")
    session_id: Optional[str] = Field(default=None, description="Session ID for multi-turn")
    app_id: Optional[str] = Field(default=None, description="Application ID")
    messages: list[dict[str, str]] = Field(..., description="Message list")
    stream: bool = Field(default=False, description="Enable streaming")
    tools: Optional[list[dict[str, Any]]] = Field(default=None, description="Tool definitions")


class ChatResponse(BaseModel):
    """Chat completion response."""
    id: str = Field(..., description="Request ID")
    session_id: Optional[str] = Field(default=None, description="Session ID")
    object: str = Field(default="chat.completion", description="Object type")
    created: int = Field(..., description="Creation timestamp")
    model: str = Field(..., description="Model name")
    choices: list[dict[str, Any]] = Field(..., description="Completion choices")
    usage: dict[str, int] = Field(..., description="Token usage")


class MCPRequest(BaseModel):
    """MCP JSON-RPC request."""
    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    method: str = Field(..., description="Method name")
    params: Optional[dict[str, Any]] = Field(default=None, description="Method parameters")
    id: Optional[int | str] = Field(default=None, description="Request ID")


class CreateAppRequest(BaseModel):
    """Create application request."""
    name: str = Field(..., description="Application name")
    description: str = Field(default="", description="Application description")
    system_prompt: str = Field(default="You are a helpful AI assistant.", description="System prompt")
    model: str = Field(default="max01", description="Model name")
    tools: list[str] = Field(default_factory=list, description="Enabled tools")
    subagents: list[SubAgentConfig] = Field(default_factory=list, description="Subagent configurations")
    skills: list[str] = Field(default_factory=list, description="Skill file paths or skill ids")
    mcp_servers: list[str] = Field(default_factory=list, description="Bound MCP server ids")
    memory_enabled: bool = Field(default=False, description="Enable memory")
    max_turns: int = Field(default=50, description="Maximum conversation turns")
    temperature: float = Field(default=0.7, description="Model temperature")
    timeout: int = Field(default=120, description="Timeout in seconds")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Extension metadata")


class UpdateAppRequest(BaseModel):
    """Update application request."""
    name: Optional[str] = Field(default=None, description="Application name")
    description: Optional[str] = Field(default=None, description="Application description")
    system_prompt: Optional[str] = Field(default=None, description="System prompt")
    model: Optional[str] = Field(default=None, description="Model name")
    tools: Optional[list[str]] = Field(default=None, description="Enabled tools")
    subagents: Optional[list[SubAgentConfig]] = Field(default=None, description="Subagent configurations")
    skills: Optional[list[str]] = Field(default=None, description="Skill file paths or skill ids")
    mcp_servers: Optional[list[str]] = Field(default=None, description="Bound MCP server ids")
    memory_enabled: Optional[bool] = Field(default=None, description="Enable memory")
    max_turns: Optional[int] = Field(default=None, description="Maximum conversation turns")
    temperature: Optional[float] = Field(default=None, description="Model temperature")
    timeout: Optional[int] = Field(default=None, description="Timeout in seconds")
    metadata: Optional[dict[str, Any]] = Field(default=None, description="Extension metadata")


class CreateSessionRequest(BaseModel):
    """Create session request."""
    app_id: str = Field(..., description="Application ID")
    user_id: str = Field(default="", description="User identifier")
    title: str = Field(default="", description="Session title")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Extension metadata")


class AppListResponse(BaseModel):
    """Application list response."""
    total: int = Field(..., description="Total count")
    apps: list[AppConfig] = Field(..., description="Application list")


class SessionListResponse(BaseModel):
    """Session list response."""
    total: int = Field(..., description="Total count")
    sessions: list[Session] = Field(..., description="Session list")


class MessageListResponse(BaseModel):
    """Message list response."""
    session_id: str = Field(..., description="Session ID")
    total: int = Field(..., description="Total count")
    messages: list[Message] = Field(..., description="Message list")
