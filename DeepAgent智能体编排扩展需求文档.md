# DeepAgent 智能体编排扩展需求文档

## 1. 项目背景

### 1.1 当前状态

P1 阶段已完成 DeepAgent 的基础部署和 AI 网关联调：

| 已完成能力 | 说明 |
|---|---|
| FastAPI 服务器 | `/v1/chat/completions` 和 `/mcp` 端点 |
| AI 网关联调 | 模型调用（经 AI 网关路由到 max01） |
| MCP 工具对接 | 工具列表发现和调用（经 AI 网关 MCP 端点） |
| OpenTelemetry | `agent.run` → `gen_ai.chat` → `mcp.tools.call` 三层 Span |
| 错误处理 | 错误分类和指数退避重试 |
| 端到端验证 | 4/4 测试通过 |

### 1.2 扩展目标

在 P1 基础上，基于上游 DeepAgent 已有能力，补充以下核心功能：

| 扩展方向 | 目标 | 核心价值 |
|---|---|---|
| **智能体编排** | 多智能体协作、子智能体委派、任务规划 | 支持复杂任务的分解和并行执行 |
| **应用管理** | 多应用创建、配置、生命周期管理 | 支持不同业务场景的智能体应用 |
| **会话管理** | 会话持久化、历史查询、上下文管理 | 支持多轮对话和会话隔离 |
| **记忆系统** | 短期记忆 + 长期记忆 | 支持用户偏好和知识积累 |

### 1.3 技术路线

基于上游 DeepAgent 框架的已有能力进行扩展，不重复造轮子：

```text
当前 server.py (FastAPI)
  │
  ├── 智能体编排
  │   ├── create_deep_agent(subagents=[...])    ← 上游 SubAgentMiddleware
  │   ├── create_deep_agent(skills=[...])       ← 上游 SkillsMiddleware
  │   └── create_deep_agent(memory=[...])       ← 上游 MemoryMiddleware
  │
  ├── 会话管理
  │   ├── checkpointer=SqliteSaver/PostgresSaver ← 上游 Checkpointer 接口
  │   └── store=SqliteStore/PostgresStore        ← 上游 Store 接口
  │
  └── 应用管理
      ├── AppConfig → create_deep_agent(...)     ← 应用配置映射到智能体参数
      └── AgentFactory                            ← 新增：智能体工厂
```

---

## 2. 智能体编排

### 2.1 功能概述

利用上游 DeepAgent 的 `SubAgentMiddleware`、`SkillsMiddleware` 和 `MemoryMiddleware`，实现多智能体协作编排。

### 2.2 子智能体系统

#### 2.2.1 子智能体定义

支持通过配置文件定义子智能体，每个子智能体有独立的角色、工具和上下文。

```python
# 子智能体规格
SubAgent = {
    "name": "researcher",              # 唯一标识
    "description": "负责信息检索和研究",  # 主智能体据此决定何时委派
    "system_prompt": "你是一个研究助手...",
    "tools": [search_web, read_document],  # 可用工具
    "model": "max01",                    # 可覆盖主模型
    "skills": ["/skills/research.md"],   # 技能文件
    "permissions": [...],                # 文件权限
}
```

#### 2.2.2 子智能体类型

| 类型 | 类 | 说明 | 适用场景 |
|---|---|---|---|
| 同步子智能体 | `SubAgent` | 通过 `task` 工具同步调用 | 一般任务委派 |
| 编译子智能体 | `CompiledSubAgent` | 预编译的 Runnable 子智能体 | 复杂逻辑、自定义流程 |
| 异步子智能体 | `AsyncSubAgent` | 后台异步执行 | 长时间运行任务 |

#### 2.2.3 编排模式

**模式一：主从编排**

```text
主智能体 (Orchestrator)
  ├── task("researcher", "调研竞品A的特点")
  ├── task("coder", "实现功能X")
  └── task("reviewer", "审查代码质量")
```

主智能体通过 `task` 工具将子任务委派给专业子智能体，收集结果后汇总。

**模式二：异步并行**

```text
主智能体 (Orchestrator)
  ├── async_launch("researcher", "调研竞品")  → 后台执行
  ├── async_launch("analyst", "分析数据")     → 后台执行
  └── 等待所有任务完成 → 汇总输出
```

通过 `AsyncSubAgent` 实现并行任务执行。

**模式三：链式传递**

```text
智能体A → 中间结果 → 智能体B → 最终结果 → 智能体C
```

通过 `CompiledSubAgent` 自定义执行链。

### 2.3 技能系统

#### 2.3.1 技能定义

技能是 Markdown 文件，包含专业知识和操作指南，通过 `SkillsMiddleware` 注入到智能体。

```text
skills/
├── travel-assistant.md      # 旅行助手技能
├── code-review.md           # 代码审查技能
├── customer-service.md      # 客服技能
└── data-analysis.md         # 数据分析技能
```

#### 2.3.2 技能加载

```python
agent = create_deep_agent(
    model=model,
    skills=["/skills/travel-assistant.md", "/skills/code-review.md"],
)
```

### 2.4 任务规划

#### 2.4.1 规划流程

```text
用户请求 → 主智能体分析 → 任务分解 → 子任务分配 → 并行/串行执行 → 结果汇总 → 返回用户
```

#### 2.4.2 规划策略

| 策略 | 说明 | 适用场景 |
|---|---|---|
| 单步执行 | 直接执行，不分解 | 简单问题 |
| 顺序分解 | 按步骤依次执行 | 有依赖关系的多步任务 |
| 并行分解 | 无依赖的子任务并行执行 | 可并行的独立子任务 |
| 动态规划 | 根据中间结果调整后续计划 | 复杂、不确定的任务 |

### 2.5 需求清单

| 编号 | 需求 | 优先级 | 说明 |
|---|---|---|---|
| AG-01 | 支持定义同步子智能体 | P2 | 通过 `SubAgent` 配置 |
| AG-02 | 支持定义异步子智能体 | P3 | 通过 `AsyncSubAgent` 配置 |
| AG-03 | 支持技能文件加载 | P2 | 通过 `SkillsMiddleware` |
| AG-04 | 支持任务自动分解 | P2 | 主智能体自动识别并委派 |
| AG-05 | 支持子智能体结果汇总 | P2 | 主智能体收集并整合子任务结果 |
| AG-06 | 支持子智能体间上下文传递 | P3 | 通过 `CompiledSubAgent` 实现 |

---

## 3. 应用管理

### 3.1 功能概述

应用（App）是智能体的业务实例。每个应用定义了一组完整的智能体配置（模型、工具、子智能体、技能、系统提示词等），面向特定业务场景。

### 3.2 应用数据模型

```python
class AppConfig(BaseModel):
    """应用配置"""
    app_id: str                          # 应用唯一标识
    name: str                            # 应用名称
    description: str                     # 应用描述
    system_prompt: str                   # 系统提示词
    model: str                           # 使用的模型名称
    tools: list[str]                     # 启用的工具列表
    subagents: list[SubAgentConfig]      # 子智能体配置
    skills: list[str]                    # 技能文件路径
    memory_enabled: bool = False         # 是否启用记忆
    max_turns: int = 50                  # 最大对话轮次
    temperature: float = 0.7             # 模型温度
    timeout: int = 120                   # 超时时间（秒）
    metadata: dict = {}                  # 扩展元数据

class SubAgentConfig(BaseModel):
    """子智能体配置"""
    name: str
    description: str
    system_prompt: str
    tools: list[str] = []
    model: str = ""                      # 空则继承主模型
```

### 3.3 应用生命周期

```text
创建 (create) → 配置 (configure) → 激活 (activate) → 运行 (running) → 停用 (deactivate) → 删除 (delete)
```

| 状态 | 说明 |
|---|---|
| create | 应用已创建，尚未配置 |
| configure | 应用已配置，等待激活 |
| activate | 应用已激活，可以接收请求 |
| running | 应用正在处理请求 |
| deactivate | 应用已停用，不再接收新请求 |
| delete | 应用已删除 |

### 3.4 智能体工厂

应用配置到智能体实例的映射通过智能体工厂完成：

```python
class AgentFactory:
    """根据应用配置创建智能体实例"""
    
    def create_agent(self, app_config: AppConfig) -> CompiledStateGraph:
        """从 AppConfig 创建 DeepAgent 实例"""
        
        # 1. 创建模型
        model = ChatOpenAI(
            model=app_config.model,
            base_url=MODEL_BASE_URL,
            api_key=MODEL_API_KEY,
            temperature=app_config.temperature,
            timeout=app_config.timeout,
        )
        
        # 2. 构建子智能体
        subagents = [
            SubAgent(
                name=sa.name,
                description=sa.description,
                system_prompt=sa.system_prompt,
            )
            for sa in app_config.subagents
        ]
        
        # 3. 创建智能体
        agent = create_deep_agent(
            model=model,
            system_prompt=app_config.system_prompt,
            subagents=subagents if subagents else None,
            skills=app_config.skills if app_config.skills else None,
            memory=["/memory/default.md"] if app_config.memory_enabled else None,
            checkpointer=self.checkpointer,
            store=self.store,
        )
        
        return agent
```

### 3.5 应用注册表

```python
class AppRegistry:
    """应用注册表，管理所有应用配置"""
    
    def __init__(self, storage_path: str = "data/apps.json"):
        self.storage_path = storage_path
        self.apps: dict[str, AppConfig] = {}
    
    def register(self, config: AppConfig) -> str: ...
    def get(self, app_id: str) -> AppConfig: ...
    def list(self) -> list[AppConfig]: ...
    def update(self, app_id: str, config: AppConfig) -> None: ...
    def delete(self, app_id: str) -> None: ...
    def activate(self, app_id: str) -> None: ...
    def deactivate(self, app_id: str) -> None: ...
```

### 3.6 需求清单

| 编号 | 需求 | 优先级 | 说明 |
|---|---|---|---|
| APP-01 | 支持创建应用 | P2 | POST /apps |
| APP-02 | 支持查询应用列表 | P2 | GET /apps |
| APP-03 | 支持查询应用详情 | P2 | GET /apps/{app_id} |
| APP-04 | 支持更新应用配置 | P2 | PUT /apps/{app_id} |
| APP-05 | 支持删除应用 | P3 | DELETE /apps/{app_id} |
| APP-06 | 支持应用激活/停用 | P2 | POST /apps/{app_id}/activate |
| APP-07 | 应用配置持久化 | P2 | 存储到 SQLite/JSON 文件 |
| APP-08 | 支持应用级模型覆盖 | P3 | 不同应用可使用不同模型 |
| APP-09 | 支持预置应用模板 | P3 | 提供常用场景的默认配置 |

---

## 4. 会话管理

### 4.1 功能概述

利用上游 DeepAgent 的 `Checkpointer` 和 `Store` 接口，实现会话状态持久化和多轮对话管理。

### 4.2 会话数据模型

```python
class Session(BaseModel):
    """会话"""
    session_id: str                      # 会话唯一标识
    app_id: str                          # 所属应用
    user_id: str                         # 用户标识
    title: str = ""                      # 会话标题
    status: str = "active"               # 状态：active / archived / deleted
    created_at: datetime                 # 创建时间
    updated_at: datetime                 # 最后更新时间
    message_count: int = 0               # 消息数量
    metadata: dict = {}                  # 扩展元数据

class Message(BaseModel):
    """消息"""
    role: str                            # user / assistant / system / tool
    content: str                         # 消息内容
    tool_calls: list[dict] = []          # 工具调用（assistant）
    tool_call_id: str = ""               # 工具调用 ID（tool）
    timestamp: datetime                  # 时间戳
    token_count: int = 0                 # Token 消耗
```

### 4.3 会话持久化

#### 4.3.1 Checkpointer 集成

使用 LangGraph 的 Checkpointer 接口持久化会话状态：

```python
# 开发环境：SQLite
from langgraph.checkpoint.sqlite import SqliteSaver
checkpointer = SqliteSaver.from_conn_string("data/sessions.db")

# 生产环境：PostgreSQL
from langgraph.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver.from_conn_string(DATABASE_URL)
```

#### 4.3.2 会话与 Checkpointer 的映射

```text
session_id → thread_id (Checkpointer)
  │
  ├── checkpoint_1: [user_msg_1, assistant_msg_1]
  ├── checkpoint_2: [user_msg_2, assistant_msg_2]
  └── checkpoint_N: [user_msg_N, assistant_msg_N]
```

每次对话交互自动创建 checkpoint，支持会话恢复和历史回溯。

#### 4.3.3 Store 集成

使用 LangGraph 的 Store 接口存储跨会话的长期状态：

```python
# 开发环境：SQLite
from langgraph.store.sqlite import SqliteStore
store = SqliteStore.from_conn_string("data/state.db")

# 生产环境：PostgreSQL
from langgraph.store.postgres import PostgresStore
store = PostgresStore.from_conn_string(DATABASE_URL)
```

### 4.4 会话管理器

```python
class SessionManager:
    """会话管理器"""
    
    def __init__(self, checkpointer, store):
        self.checkpointer = checkpointer
        self.store = store
    
    async def create_session(self, app_id: str, user_id: str) -> Session:
        """创建新会话"""
        
    async def get_session(self, session_id: str) -> Session:
        """获取会话详情"""
        
    async def list_sessions(self, user_id: str, app_id: str = None) -> list[Session]:
        """列出用户的会话"""
        
    async def delete_session(self, session_id: str) -> None:
        """删除会话"""
        
    async def get_history(self, session_id: str, limit: int = 50) -> list[Message]:
        """获取会话历史消息"""
        
    async def archive_session(self, session_id: str) -> None:
        """归档会话"""
```

### 4.5 上下文管理

#### 4.5.1 上下文窗口策略

| 策略 | 说明 | 适用场景 |
|---|---|---|
| 全量传递 | 传递所有历史消息 | 短对话（< 20 轮） |
| 滑动窗口 | 只传递最近 N 轮消息 | 一般对话 |
| 摘要压缩 | 通过 `SummarizationMiddleware` 压缩历史 | 长对话 |
| 智能裁剪 | 根据相关性选择性传递 | 超长对话 |

#### 4.5.2 上下文压缩

利用上游 `SummarizationMiddleware` 自动压缩长对话：

```python
from deepagents.middleware.summarization import create_summarization_middleware

agent = create_deep_agent(
    model=model,
    middleware=[create_summarization_middleware(
        model=model,
        max_tokens=4000,      # 上下文窗口限制
        trigger="auto",       # 自动触发压缩
    )],
)
```

### 4.6 需求清单

| 编号 | 需求 | 优先级 | 说明 |
|---|---|---|---|
| SES-01 | 支持创建会话 | P2 | POST /sessions |
| SES-02 | 支持查询会话列表 | P2 | GET /sessions |
| SES-03 | 支持查询会话详情 | P2 | GET /sessions/{session_id} |
| SES-04 | 支持删除会话 | P3 | DELETE /sessions/{session_id} |
| SES-05 | 支持会话历史查询 | P2 | GET /sessions/{session_id}/messages |
| SES-06 | 支持会话状态持久化 | P2 | 通过 Checkpointer 实现 |
| SES-07 | 支持上下文窗口管理 | P2 | 滑动窗口 / 摘要压缩 |
| SES-08 | 支持会话归档 | P3 | POST /sessions/{session_id}/archive |
| SES-09 | 支持跨会话长期记忆 | P3 | 通过 Store 实现 |
| SES-10 | 支持会话标题自动生成 | P3 | 根据首条消息自动生成标题 |

---

## 5. 记忆系统

### 5.1 功能概述

利用上游 `MemoryMiddleware` 实现短期记忆（会话内）和长期记忆（跨会话）。

### 5.2 记忆类型

| 类型 | 存储位置 | 生命周期 | 说明 |
|---|---|---|---|
| 短期记忆 | Checkpointer | 会话内 | 当前对话上下文，自动管理 |
| 长期记忆 | Store / 文件系统 | 跨会话持久 | 用户偏好、知识积累 |
| 工作记忆 | Agent State | 任务内 | 当前任务的中间结果 |

### 5.3 长期记忆实现

```python
# 通过 MemoryMiddleware 注入长期记忆
agent = create_deep_agent(
    model=model,
    memory=[
        "/memory/user_preferences.md",   # 用户偏好
        "/memory/domain_knowledge.md",   # 领域知识
    ],
    store=store,  # 持久化存储
)
```

### 5.4 需求清单

| 编号 | 需求 | 优先级 | 说明 |
|---|---|---|---|
| MEM-01 | 支持短期记忆（会话内上下文） | P2 | 通过 Checkpointer 自动管理 |
| MEM-02 | 支持长期记忆文件 | P2 | 通过 MemoryMiddleware |
| MEM-03 | 支持记忆读写 API | P3 | GET/PUT /memory/{key} |
| MEM-04 | 支持按用户隔离记忆 | P3 | 不同用户记忆独立存储 |

---

## 6. API 接口设计

### 6.1 接口总览

| 模块 | 接口 | 方法 | 说明 |
|---|---|---|---|
| 应用管理 | `/v1/apps` | POST | 创建应用 |
| | `/v1/apps` | GET | 查询应用列表 |
| | `/v1/apps/{app_id}` | GET | 查询应用详情 |
| | `/v1/apps/{app_id}` | PUT | 更新应用配置 |
| | `/v1/apps/{app_id}` | DELETE | 删除应用 |
| | `/v1/apps/{app_id}/activate` | POST | 激活应用 |
| | `/v1/apps/{app_id}/deactivate` | POST | 停用应用 |
| 会话管理 | `/v1/sessions` | POST | 创建会话 |
| | `/v1/sessions` | GET | 查询会话列表 |
| | `/v1/sessions/{session_id}` | GET | 查询会话详情 |
| | `/v1/sessions/{session_id}` | DELETE | 删除会话 |
| | `/v1/sessions/{session_id}/messages` | GET | 查询历史消息 |
| | `/v1/sessions/{session_id}/archive` | POST | 归档会话 |
| 聊天接口 | `/v1/chat/completions` | POST | 聊天完成（已有，扩展 session_id） |
| | `/v1/chat/completions` | POST | 流式聊天（扩展 `stream: true`） |
| 记忆管理 | `/v1/memory/{key}` | GET | 读取记忆 |
| | `/v1/memory/{key}` | PUT | 写入记忆 |
| | `/v1/memory` | GET | 列出记忆 |
| MCP | `/mcp` | POST | MCP 端点（已有） |
| 健康检查 | `/health` | GET | 健康检查（已有） |

### 6.2 聊天接口扩展

在现有 `/v1/chat/completions` 基础上扩展 `session_id` 参数：

```json
// 请求
{
    "model": "max01",
    "session_id": "sess_abc123",        // 新增：会话 ID
    "app_id": "app_travel",             // 新增：应用 ID
    "messages": [
        {"role": "user", "content": "帮我查一下北京到上海的火车票"}
    ],
    "stream": false
}

// 响应
{
    "id": "req_xyz789",
    "session_id": "sess_abc123",        // 新增：返回会话 ID
    "object": "chat.completion",
    "created": 1754300000,
    "model": "max01",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "好的，我来帮您查询..."
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {
        "prompt_tokens": 100,
        "completion_tokens": 50,
        "total_tokens": 150
    }
}
```

### 6.3 流式聊天接口

```json
// 请求
{
    "model": "max01",
    "session_id": "sess_abc123",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": true
}

// SSE 响应
data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{"content":"你"},"index":0}]}

data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{"content":"好"},"index":0}]}

data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{},"finish_reason":"stop","index":0}]}

data: [DONE]
```

### 6.4 应用管理接口

#### 创建应用

```
POST /v1/apps
Content-Type: application/json

{
    "name": "旅行助手",
    "description": "帮助用户规划旅行、查询交通和住宿",
    "system_prompt": "你是一个旅行助手，帮助用户规划旅行...",
    "model": "max01",
    "tools": ["query_train_tickets", "query_hotels", "query_weather"],
    "subagents": [
        {
            "name": "ticket-agent",
            "description": "查询交通票务信息",
            "system_prompt": "你是票务查询助手...",
            "tools": ["query_train_tickets", "query_flights"]
        },
        {
            "name": "hotel-agent",
            "description": "查询住宿信息",
            "system_prompt": "你是住宿查询助手...",
            "tools": ["query_hotels"]
        }
    ],
    "skills": ["/skills/travel-assistant.md"],
    "memory_enabled": true
}

// 响应 201
{
    "app_id": "app_travel_001",
    "name": "旅行助手",
    "status": "created",
    "created_at": "2026-08-04T10:00:00Z"
}
```

#### 查询应用列表

```
GET /v1/apps?status=active&limit=20&offset=0

// 响应 200
{
    "total": 5,
    "apps": [
        {
            "app_id": "app_travel_001",
            "name": "旅行助手",
            "status": "active",
            "created_at": "2026-08-04T10:00:00Z"
        }
    ]
}
```

### 6.5 会话管理接口

#### 创建会话

```
POST /v1/sessions
Content-Type: application/json

{
    "app_id": "app_travel_001",
    "user_id": "user_001",
    "title": "北京到上海出差规划"
}

// 响应 201
{
    "session_id": "sess_abc123",
    "app_id": "app_travel_001",
    "user_id": "user_001",
    "title": "北京到上海出差规划",
    "status": "active",
    "created_at": "2026-08-04T10:00:00Z"
}
```

#### 查询会话列表

```
GET /v1/sessions?user_id=user_001&app_id=app_travel_001&status=active&limit=20

// 响应 200
{
    "total": 3,
    "sessions": [
        {
            "session_id": "sess_abc123",
            "app_id": "app_travel_001",
            "title": "北京到上海出差规划",
            "status": "active",
            "message_count": 12,
            "created_at": "2026-08-04T10:00:00Z",
            "updated_at": "2026-08-04T11:30:00Z"
        }
    ]
}
```

#### 查询历史消息

```
GET /v1/sessions/sess_abc123/messages?limit=50&order=asc

// 响应 200
{
    "session_id": "sess_abc123",
    "total": 12,
    "messages": [
        {"role": "user", "content": "帮我查一下北京到上海的火车票", "timestamp": "2026-08-04T10:00:00Z"},
        {"role": "assistant", "content": "好的，我来帮您查询...", "timestamp": "2026-08-04T10:00:05Z"},
        {"role": "tool", "content": "G101 北京南→上海虹桥 07:00-11:28 ¥553", "tool_call_id": "tc_001", "timestamp": "2026-08-04T10:00:06Z"},
        {"role": "assistant", "content": "查到以下车次...", "timestamp": "2026-08-04T10:00:08Z"}
    ]
}
```

---

## 7. 数据模型

### 7.1 存储方案

| 数据类型 | 开发环境 | 生产环境 | 说明 |
|---|---|---|---|
| 应用配置 | JSON 文件 | PostgreSQL | `data/apps.json` / `apps` 表 |
| 会话状态 | SQLite (Checkpointer) | PostgreSQL (Checkpointer) | LangGraph 原生支持 |
| 长期状态 | SQLite (Store) | PostgreSQL (Store) | LangGraph 原生支持 |
| 会话元数据 | SQLite | PostgreSQL | `sessions` 表 |
| 消息记录 | SQLite | PostgreSQL | `messages` 表 |

### 7.2 数据库表设计

#### apps 表

```sql
CREATE TABLE apps (
    app_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    system_prompt TEXT,
    model TEXT NOT NULL,
    tools TEXT,              -- JSON array
    subagents TEXT,          -- JSON array
    skills TEXT,             -- JSON array
    memory_enabled BOOLEAN DEFAULT FALSE,
    max_turns INTEGER DEFAULT 50,
    temperature REAL DEFAULT 0.7,
    timeout INTEGER DEFAULT 120,
    status TEXT DEFAULT 'created',
    metadata TEXT,           -- JSON object
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### sessions 表

```sql
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    title TEXT DEFAULT '',
    status TEXT DEFAULT 'active',
    message_count INTEGER DEFAULT 0,
    metadata TEXT,           -- JSON object
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(app_id)
);

CREATE INDEX idx_sessions_user ON sessions(user_id);
CREATE INDEX idx_sessions_app ON sessions(app_id);
CREATE INDEX idx_sessions_status ON sessions(status);
```

#### messages 表

```sql
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT,
    tool_calls TEXT,         -- JSON array
    tool_call_id TEXT,
    token_count INTEGER DEFAULT 0,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
);

CREATE INDEX idx_messages_session ON messages(session_id);
```

---

## 8. 项目结构

### 8.1 新增目录结构

```text
deepagents/
├── AGENTS.md
├── .env
├── mcp.json
├── README.md
├── scripts/
│   ├── setup.sh
│   ├── start.sh
│   └── verify.sh
├── data/                          # 运行时数据（不提交 Git）
│   ├── apps.json                  # 应用配置
│   ├── sessions.db                # 会话数据库（SQLite）
│   └── state.db                   # 状态数据库（SQLite）
├── skills/                        # 技能文件
│   ├── travel-assistant.md
│   └── code-review.md
└── deepagents/libs/deepagents/deepagents/
    ├── server.py                  # FastAPI 服务器（扩展）
    ├── main.py                    # 入口脚本
    ├── otel_config.py             # OpenTelemetry 配置
    ├── error_handler.py           # 错误处理
    ├── app_manager.py             # 新增：应用管理
    ├── session_manager.py         # 新增：会话管理
    ├── agent_factory.py           # 新增：智能体工厂
    └── models.py                  # 新增：数据模型定义
```

### 8.2 模块职责

| 模块 | 职责 | 依赖 |
|---|---|---|
| `server.py` | HTTP 接口层，路由请求到各管理器 | FastAPI |
| `app_manager.py` | 应用 CRUD、激活/停用、配置持久化 | `models.py` |
| `session_manager.py` | 会话 CRUD、历史查询、归档 | `models.py`, Checkpointer |
| `agent_factory.py` | 根据 AppConfig 创建 DeepAgent 实例 | `app_manager.py`, DeepAgent |
| `models.py` | 数据模型定义（Pydantic） | pydantic |

---

## 9. 开发计划

### 9.1 阶段划分

#### P2 阶段：核心功能

| 任务 | 编号 | 说明 | 依赖 |
|---|---|---|---|
| 数据模型定义 | T-01 | 定义 AppConfig, Session, Message 等模型 | 无 |
| 应用管理 | T-02 | 实现 AppRegistry 和 AppManager | T-01 |
| 智能体工厂 | T-03 | 实现 AgentFactory | T-01, T-02 |
| 会话管理 | T-04 | 实现 SessionManager + Checkpointer 集成 | T-01 |
| 聊天接口扩展 | T-05 | 扩展 `/v1/chat/completions` 支持 session_id 和 app_id | T-03, T-04 |
| 应用管理 API | T-06 | 实现 `/v1/apps` 系列接口 | T-02 |
| 会话管理 API | T-07 | 实现 `/v1/sessions` 系列接口 | T-04 |
| 集成测试 | T-08 | 测试完整流程 | T-05, T-06, T-07 |

#### P3 阶段：增强功能

| 任务 | 编号 | 说明 | 依赖 |
|---|---|---|---|
| 子智能体编排 | T-09 | 实现多智能体协作 | T-03 |
| 流式响应 | T-10 | 实现 SSE 流式输出 | T-05 |
| 记忆系统 | T-11 | 实现长期记忆读写 | T-04 |
| 上下文压缩 | T-12 | 长对话自动摘要 | T-04 |
| 应用模板 | T-13 | 预置常用应用模板 | T-02 |
| 会话标题生成 | T-14 | 自动根据首条消息生成标题 | T-04 |
| 生产数据库支持 | T-15 | 从 SQLite 迁移到 PostgreSQL | T-04 |

### 9.2 P2 验收标准

| 验收项 | 标准 |
|---|---|
| 应用管理 | 可创建、查询、更新、删除应用 |
| 会话管理 | 可创建会话、查询历史、多轮对话 |
| 聊天扩展 | `/v1/chat/completions` 支持 session_id，同一会话多轮对话上下文连续 |
| 智能体工厂 | 应用配置可正确映射到 DeepAgent 实例 |
| 持久化 | 服务重启后会话数据不丢失 |
| Trace | 所有新接口都有对应的 OTel Span |

### 9.3 P3 验收标准

| 验收项 | 标准 |
|---|---|
| 子智能体 | 主智能体可自动委派子任务给专业子智能体 |
| 流式响应 | 支持 SSE 流式输出，首 Token 延迟 < 1s |
| 记忆 | 跨会话记忆可正确读写和隔离 |
| 上下文压缩 | 超过 20 轮的对话自动触发摘要压缩 |

---

## 10. 非功能需求

### 10.1 性能

| 指标 | 目标值 | 说明 |
|---|---|---|
| 聊天首 Token 延迟 | < 2s | 从请求到首个 Token 返回 |
| 会话创建延迟 | < 100ms | 不含智能体初始化 |
| 会话列表查询 | < 200ms | 100 条以内 |
| 并发会话数 | >= 50 | 单实例 |

### 10.2 可用性

| 指标 | 目标值 |
|---|---|
| 服务可用性 | >= 99.5% |
| 会话数据持久性 | 不丢失 |
| 优雅降级 | 模型不可用时返回明确错误 |

### 10.3 安全

| 需求 | 说明 |
|---|---|
| 应用隔离 | 不同应用的数据严格隔离 |
| 用户隔离 | 不同用户的会话和记忆严格隔离 |
| 敏感信息 | Trace/日志中不输出 API Key 和完整 Prompt |
| 输入校验 | 所有 API 入参进行格式和长度校验 |

### 10.4 可观测性

| 需求 | 说明 |
|---|---|
| 应用 Span | 每个应用请求创建 `app.request` Span |
| 会话 Span | 每次对话创建 `session.chat` Span |
| 子智能体 Span | 子智能体调用创建 `agent.subagent` Span |
| 记忆 Span | 记忆读写创建 `memory.read` / `memory.write` Span |

---

## 11. 风险与约束

| 风险 | 影响 | 控制措施 |
|---|---|---|
| Checkpointer 兼容性 | SQLite 不适合高并发 | P2 用 SQLite 开发，P3 迁移到 PostgreSQL |
| 子智能体上下文隔离 | 子智能体无法访问主智能体的完整上下文 | 通过 `task` 工具显式传递必要信息 |
| 长对话性能 | 消息过多导致推理变慢 | P2 实现滑动窗口，P3 实现摘要压缩 |
| 应用配置热更新 | 修改配置后需要重新创建智能体实例 | 使用智能体实例池，支持懒加载 |
| 上游版本升级 | DeepAgent API 可能变更 | 锁定上游版本，升级前充分测试 |

---

## 12. 附录

### 12.1 术语表

| 术语 | 说明 |
|---|---|
| App | 应用，智能体的业务实例，面向特定场景 |
| Session | 会话，一次连续对话的上下文 |
| SubAgent | 子智能体，由主智能体委派执行特定任务 |
| Checkpointer | LangGraph 的会话状态持久化接口 |
| Store | LangGraph 的跨会话状态存储接口 |
| Skill | 技能，Markdown 格式的专业知识文件 |
| Memory | 记忆，包括短期（会话内）和长期（跨会话）记忆 |
| AgentFactory | 智能体工厂，根据应用配置创建智能体实例 |

### 12.2 参考资料

- DeepAgent 上游项目：`github.com/langchain-ai/deepagents`
- LangGraph Checkpointer：`langchain-ai/langgraph` 文档
- LangGraph Store：`langchain-ai/langgraph` 文档
- 本项目 P1 需求文档：`DeepAgent开源部署需求文档.md`
- 本项目对接方案：`对接联调方案.md`
