# DeepAgent 智能体编排平台详细需求文档

> 版本：v2.0  
> 日期：2026-08-04  
> 状态：待评审

---

## 目录

1. [项目概述](#1-项目概述)
2. [技术架构](#2-技术架构)
3. [智能体编排](#3-智能体编排)
4. [应用管理](#4-应用管理)
5. [会话管理](#5-会话管理)
6. [记忆系统](#6-记忆系统)
7. [聊天接口与流式响应](#7-聊天接口与流式响应)
8. [MCP 工具对接](#8-mcp-工具对接)
9. [可观测性与 Trace](#9-可观测性与-trace)
10. [错误处理与容错](#10-错误处理与容错)
11. [API 接口设计](#11-api-接口设计)
12. [数据模型与数据库设计](#12-数据模型与数据库设计)
13. [安全要求](#13-安全要求)
14. [性能要求](#14-性能要求)
15. [部署配置](#15-部署配置)
16. [测试策略](#16-测试策略)
17. [开发计划](#17-开发计划)
18. [验收标准](#18-验收标准)

---

## 1. 项目概述

### 1.1 项目背景

DeepAgent 是基于 LangChain 官方开源的生产级智能体编排框架，基于 LangGraph 构建。本项目在 P1 阶段已完成基础部署和 AI 网关联调，现需扩展智能体编排、应用管理、会话管理等功能，形成完整的智能体编排平台。

### 1.2 项目定位

| 层级 | 职责 | 不负责 |
|---|---|---|
| **本项目（DeepAgent 编排平台）** | 智能体编排、应用管理、会话管理、记忆系统、流式响应 | 网关路由、模型供应商密钥管理 |
| **AI 网关（其他项目）** | 模型路由、MCP 接入、身份解析、策略执行、审计、Trace 透传 | Agent 任务规划、长期记忆 |

### 1.3 已完成能力（P1 阶段）

| 能力 | 说明 | 状态 |
|---|---|---|
| FastAPI 服务器 | `/v1/chat/completions` 和 `/mcp` 端点 | 已完成 |
| AI 网关联调 | 模型调用（经 AI 网关路由到 max01） | 已完成 |
| MCP 工具对接 | 工具列表发现和调用（经 AI 网关 MCP 端点） | 已完成 |
| OpenTelemetry | `agent.run` → `gen_ai.chat` → `mcp.tools.call` 三层 Span | 已完成 |
| 错误处理 | 错误分类和指数退避重试 | 已完成 |
| 端到端验证 | 4/4 测试通过 | 已完成 |

### 1.4 扩展目标

| 扩展方向 | 目标 | 核心价值 | 优先级 |
|---|---|---|---|
| **智能体编排** | 多智能体协作、子智能体委派、任务规划 | 支持复杂任务的分解和并行执行 | P2 |
| **应用管理** | 多应用创建、配置、生命周期管理 | 支持不同业务场景的智能体应用 | P2 |
| **会话管理** | 会话持久化、历史查询、上下文管理 | 支持多轮对话和会话隔离 | P2 |
| **记忆系统** | 短期记忆 + 长期记忆 | 支持用户偏好和知识积累 | P2 |
| **流式响应** | SSE 流式输出 | 提升用户体验，支持实时输出 | P2 |
| **上下文压缩** | 长对话自动摘要 | 支持超长对话不丢失上下文 | P3 |

### 1.5 技术路线

基于上游 DeepAgent 框架的已有能力进行扩展，不重复造轮子：

```text
当前 server.py (FastAPI)
  │
  ├── 智能体编排
  │   ├── create_deep_agent(subagents=[SubAgent|CompiledSubAgent|AsyncSubAgent])
  │   │                                              ← 上游 SubAgentMiddleware + AsyncSubAgentMiddleware
  │   ├── create_deep_agent(skills=[...])            ← 上游 SkillsMiddleware
  │   └── create_deep_agent(memory=[...])            ← 上游 MemoryMiddleware
  │
  ├── 会话管理
  │   ├── checkpointer=SqliteSaver/PostgresSaver     ← 上游 Checkpointer 接口
  │   ├── store=SqliteStore/PostgresStore             ← 上游 Store 接口
  │   └── SummarizationMiddleware                     ← 上游上下文压缩
  │
  ├── 应用管理
  │   ├── AppConfig → create_deep_agent(...)          ← 应用配置映射到智能体参数
  │   └── AgentFactory                                ← 智能体工厂（本项目新增）
  │
  └── 可观测性
      ├── DeepAgentTracer (OTLP)                      ← 本项目已实现
      └── traceparent 透传                             ← 对接联调方案契约
```

---

## 2. 技术架构

### 2.1 系统架构图

```text
┌─────────────────────────────────────────────────────────────────────┐
│                        智能体应用平台                                │
│  (用户会话、Agent 应用编排、Run 生命周期、结果展示)                    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTP (OpenAI-compatible)
                               │ traceparent, X-Agent-Run-Id, X-Agent-Application-Id
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    DeepAgent 编排平台 (本项目)                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  应用管理     │  │  会话管理     │  │  记忆系统     │              │
│  │  AppManager  │  │ SessionMgr   │  │ MemoryMW     │              │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘              │
│         │                 │                  │                       │
│  ┌──────▼─────────────────▼──────────────────▼───────┐              │
│  │              AgentFactory                          │              │
│  │  AppConfig → create_deep_agent(model, subagents,   │              │
│  │              skills, memory, checkpointer, store)   │              │
│  └──────────────────────┬────────────────────────────┘              │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────┐              │
│  │           DeepAgent (LangGraph)                    │              │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────────────┐  │              │
│  │  │SubAgentMW│ │SkillsMW  │ │SummarizationMW   │  │              │
│  │  └──────────┘ └──────────┘ └──────────────────┘  │              │
│  └──────────────────────┬────────────────────────────┘              │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────┐              │
│  │              FastAPI Server                        │              │
│  │  /v1/chat/completions  /v1/apps  /v1/sessions     │              │
│  │  /mcp                  /health                     │              │
│  └──────────────────────┬────────────────────────────┘              │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────┐              │
│  │           OpenTelemetry (OTLP)                     │              │
│  │  agent.run → gen_ai.chat → mcp.tools.call         │              │
│  └───────────────────────────────────────────────────┘              │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                                 ▼
┌─────────────────────┐           ┌─────────────────────┐
│     AI 网关          │           │    MCP 网关          │
│  模型路由、鉴权、     │           │  工具治理、策略、     │
│  限流、审计、Trace    │           │  协议转换、审计       │
└─────────┬───────────┘           └─────────┬───────────┘
          ▼                                 ▼
┌─────────────────────┐           ┌─────────────────────┐
│   LLM Provider      │           │   MCP Upstream      │
│   (max01 等)        │           │   (工具服务)         │
└─────────────────────┘           └─────────────────────┘
```

### 2.2 技术栈

| 组件 | 技术选型 | 版本 | 说明 |
|---|---|---|---|
| Web 框架 | FastAPI | 0.100+ | 高性能异步 API 框架 |
| ASGI 服务器 | Uvicorn | 0.23+ | 支持热重载的开发服务器 |
| 智能体框架 | DeepAgent (LangGraph) | 0.7+ | 上游开源框架 |
| 模型客户端 | langchain-openai | 0.2+ | OpenAI 兼容的模型调用 |
| HTTP 客户端 | httpx | 0.27+ | 异步 HTTP 通信 |
| 数据库（开发） | SQLite | 3.x | 轻量级本地存储 |
| 数据库（生产） | PostgreSQL | 15+ | 生产级关系数据库 |
| 可观测性 | OpenTelemetry | 1.25+ | 分布式追踪 |
| 容器化 | Docker Compose | 2.20+ | 多服务编排部署 |
| Python | 3.12+ | 3.12 | 运行时 |
| 包管理 | uv | 0.4+ | 快速 Python 包管理 |

### 2.3 上游 DeepAgent 核心能力映射

| 上游能力 | 类/模块 | 本项目使用方式 |
|---|---|---|
| 同步子智能体 | `SubAgent` | 通过 AppConfig.subagents 配置，AgentFactory 组装 |
| 编译子智能体 | `CompiledSubAgent` | 高级场景：自定义 Runnable 逻辑 |
| 异步子智能体 | `AsyncSubAgent` | 后台长任务委派 |
| 技能加载 | `SkillsMiddleware` | 通过 AppConfig.skills 配置加载 SKILL.md |
| 记忆注入 | `MemoryMiddleware` | 通过 AppConfig.memory_enabled 控制 |
| 上下文压缩 | `SummarizationMiddleware` | 长对话自动摘要 |
| 会话持久化 | `Checkpointer` (SqliteSaver/PostgresSaver) | session_id → thread_id 映射 |
| 跨会话状态 | `Store` (SqliteStore/PostgresStore) | 长期记忆和用户偏好 |
| 文件系统 | `FilesystemMiddleware` | 文件读写工具 |
| 人机协作 | `HumanInTheLoopMiddleware` | 工具调用审批 |

---

## 3. 智能体编排

### 3.1 功能概述

利用上游 DeepAgent 的 `SubAgentMiddleware`、`AsyncSubAgentMiddleware`、`SkillsMiddleware` 和 `MemoryMiddleware`，实现多智能体协作编排。

### 3.2 子智能体系统

#### 3.2.1 子智能体定义

支持通过应用配置定义子智能体，每个子智能体有独立的角色、工具和上下文。

```python
# 子智能体规格（对应上游 SubAgent TypedDict）
SubAgentConfig = {
    "name": "researcher",                # 唯一标识（主智能体据此决定何时委派）
    "description": "负责信息检索和研究",   # 动作导向的描述
    "system_prompt": "你是一个研究助手...", # 指令（包含工具使用指南和输出格式要求）
    "tools": ["search_web", "read_doc"],  # 可用工具（未指定则继承主智能体）
    "model": "max01",                     # 可覆盖主模型（格式：provider:model）
    "skills": ["/skills/research/"],      # 技能目录路径
    "permissions": [...],                 # 文件系统权限规则
}
```

#### 3.2.2 子智能体类型

| 类型 | 上游类 | 调用方式 | 适用场景 | 优先级 |
|---|---|---|---|---|
| 同步子智能体 | `SubAgent` | 通过 `task` 工具同步调用，阻塞至完成 | 一般任务委派 | P2 |
| 编译子智能体 | `CompiledSubAgent` | 通过 `task` 工具调用预编译 Runnable | 复杂逻辑、自定义流程 | P3 |
| 异步子智能体 | `AsyncSubAgent` | 通过 `async_launch` 后台执行，立即返回 task_id | 长时间运行任务 | P3 |

#### 3.2.3 编排模式

**模式一：主从编排（P2）**

```text
主智能体 (Orchestrator)
  ├── task("researcher", "调研竞品A的特点")    → 阻塞等待结果
  ├── task("coder", "实现功能X")               → 阻塞等待结果
  └── task("reviewer", "审查代码质量")          → 阻塞等待结果
  → 汇总所有子任务结果 → 返回用户
```

主智能体通过 `task` 工具将子任务委派给专业子智能体，收集结果后汇总。

**模式二：异步并行（P3）**

```text
主智能体 (Orchestrator)
  ├── async_launch("researcher", "调研竞品")   → 返回 task_id_1
  ├── async_launch("analyst", "分析数据")      → 返回 task_id_2
  ├── 检查 task_id_1 状态 → 进行中
  ├── 检查 task_id_2 状态 → 完成，获取结果
  └── 所有任务完成 → 汇总输出
```

通过 `AsyncSubAgent` 实现并行任务执行，主智能体可监控进度和发送更新。

**模式三：链式传递（P3）**

```text
智能体A → 中间结果 → 智能体B → 最终结果 → 智能体C
```

通过 `CompiledSubAgent` 自定义执行链，支持复杂的多阶段处理流程。

### 3.3 技能系统

#### 3.3.1 技能定义

技能是包含 `SKILL.md` 的目录，通过 `SkillsMiddleware` 注入到智能体。采用渐进式披露（Progressive Disclosure）模式：技能描述始终在系统提示中，完整内容按需加载。

```text
skills/
├── travel-assistant/
│   ├── SKILL.md              # 必须：YAML frontmatter + Markdown 指令
│   └── helper.py             # 可选：辅助文件
├── code-review/
│   └── SKILL.md
└── data-analysis/
    └── SKILL.md
```

SKILL.md 格式：

```markdown
---
name: travel-assistant
description: 帮助用户规划旅行、查询交通和住宿
---

# 旅行助手技能

## 使用场景
- 用户需要查询交通票务
- 用户需要规划行程

## 操作步骤
1. 确认目的地和日期
2. 查询交通方式
3. 查询住宿信息
4. 汇总推荐方案
```

#### 3.3.2 技能加载

```python
agent = create_deep_agent(
    model=model,
    skills=["/skills/travel-assistant/", "/skills/code-review/"],
)
```

技能源按顺序加载，后加载的同名技能覆盖先加载的（last-one-wins）。

### 3.4 任务规划

#### 3.4.1 规划流程

```text
用户请求 → 主智能体分析 → 任务分解 → 子任务分配 → 并行/串行执行 → 结果汇总 → 返回用户
```

#### 3.4.2 规划策略

| 策略 | 说明 | 适用场景 |
|---|---|---|
| 单步执行 | 直接执行，不分解 | 简单问题 |
| 顺序分解 | 按步骤依次执行 | 有依赖关系的多步任务 |
| 并行分解 | 无依赖的子任务并行执行 | 可并行的独立子任务 |
| 动态规划 | 根据中间结果调整后续计划 | 复杂、不确定的任务 |

### 3.5 需求清单

| 编号 | 需求 | 优先级 | 上游依赖 | 验收标准 |
|---|---|---|---|---|
| AG-01 | 支持定义同步子智能体 | P2 | `SubAgent` | 主智能体可通过 `task` 工具委派任务给子智能体并获取结果 |
| AG-02 | 支持定义异步子智能体 | P3 | `AsyncSubAgent` | 主智能体可启动后台任务，立即返回 task_id，后续查询结果 |
| AG-03 | 支持技能文件加载 | P2 | `SkillsMiddleware` | 配置技能路径后，智能体系统提示中包含技能描述 |
| AG-04 | 支持任务自动分解 | P2 | 主智能体 LLM 能力 | 复杂请求可被分解为多个子任务并委派 |
| AG-05 | 支持子智能体结果汇总 | P2 | 主智能体 LLM 能力 | 主智能体收集子任务结果后生成统一回复 |
| AG-06 | 支持子智能体间上下文传递 | P3 | `CompiledSubAgent` | 前一个子智能体输出可作为后一个的输入 |
| AG-07 | 子智能体可覆盖主模型 | P3 | `SubAgent.model` | 子智能体配置不同模型时使用指定模型 |
| AG-08 | 子智能体可配置独立权限 | P3 | `SubAgent.permissions` | 子智能体文件操作遵循独立权限规则 |

---

## 4. 应用管理

### 4.1 功能概述

应用（App）是智能体的业务实例。每个应用定义了一组完整的智能体配置（模型、工具、子智能体、技能、系统提示词等），面向特定业务场景。

### 4.2 应用数据模型

```python
class AppConfig(BaseModel):
    """应用配置"""
    app_id: str                          # 应用唯一标识（自动生成：app_{uuid8}）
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
    status: str = "created"              # 状态：created/active/inactive
    metadata: dict = {}                  # 扩展元数据
    created_at: datetime                 # 创建时间
    updated_at: datetime                 # 更新时间

class SubAgentConfig(BaseModel):
    """子智能体配置"""
    name: str                            # 唯一标识
    description: str                     # 描述
    system_prompt: str                   # 指令
    tools: list[str] = []                # 工具列表
    model: str = ""                      # 模型覆盖（空则继承主模型）
```

### 4.3 应用生命周期

```text
  ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌──────────┐
  │ created │────▶│ active  │────▶│ inactive │────▶│ deleted  │
  └─────────┘     └─────────┘     └──────────┘     └──────────┘
                       │                │
                       │   deactivate   │
                       ◀────────────────│
```

| 状态 | 说明 | 可执行操作 |
|---|---|---|
| `created` | 应用已创建，尚未激活 | activate, update, delete |
| `active` | 应用已激活，可接收请求 | chat, deactivate, update, delete |
| `inactive` | 应用已停用，不接收新请求 | activate, update, delete |

### 4.4 智能体工厂

应用配置到智能体实例的映射通过 `AgentFactory` 完成：

```python
class AgentFactory:
    """根据应用配置创建智能体实例"""
    
    def __init__(self, model_base_url, model_api_key, checkpointer=None, store=None):
        self._agent_cache: dict[str, CompiledStateGraph] = {}
    
    def create_agent(self, app_config: AppConfig, force_recreate=False) -> CompiledStateGraph:
        """从 AppConfig 创建 DeepAgent 实例"""
        
        # 1. 检查缓存
        if not force_recreate and app_config.app_id in self._agent_cache:
            return self._agent_cache[app_config.app_id]
        
        # 2. 创建模型
        model = ChatOpenAI(
            model=app_config.model,
            base_url=self.model_base_url,
            api_key=self.model_api_key,
            temperature=app_config.temperature,
            timeout=app_config.timeout,
        )
        
        # 3. 构建子智能体
        subagents = [
            SubAgent(
                name=sa.name,
                description=sa.description,
                system_prompt=sa.system_prompt,
            )
            for sa in app_config.subagents
        ]
        
        # 4. 创建智能体
        agent = create_deep_agent(
            model=model,
            system_prompt=app_config.system_prompt,
            subagents=subagents if subagents else None,
            skills=app_config.skills if app_config.skills else None,
            memory=["/memory/default.md"] if app_config.memory_enabled else None,
            checkpointer=self.checkpointer,
            store=self.store,
        )
        
        # 5. 缓存
        self._agent_cache[app_config.app_id] = agent
        return agent
    
    def invalidate_cache(self, app_id: str):
        """应用配置变更时清除缓存"""
        self._agent_cache.pop(app_id, None)
```

### 4.5 应用管理器

```python
class AppManager:
    """管理应用配置和生命周期"""
    
    def __init__(self, storage_path="data/apps.json"):
        # 开发环境：JSON 文件存储
        # 生产环境：可迁移到数据库
    
    def create_app(self, name, description, system_prompt, model, ...) -> AppConfig
    def get_app(self, app_id) -> Optional[AppConfig]
    def list_apps(self, status=None, limit=20, offset=0) -> list[AppConfig]
    def update_app(self, app_id, **kwargs) -> Optional[AppConfig]
    def delete_app(self, app_id) -> bool
    def activate_app(self, app_id) -> Optional[AppConfig]
    def deactivate_app(self, app_id) -> Optional[AppConfig]
```

### 4.6 需求清单

| 编号 | 需求 | 优先级 | 接口 | 验收标准 |
|---|---|---|---|---|
| APP-01 | 支持创建应用 | P2 | `POST /v1/apps` | 返回 app_id 和完整配置，状态为 created |
| APP-02 | 支持查询应用列表 | P2 | `GET /v1/apps` | 支持 status/limit/offset 过滤 |
| APP-03 | 支持查询应用详情 | P2 | `GET /v1/apps/{app_id}` | 返回完整配置 |
| APP-04 | 支持更新应用配置 | P2 | `PUT /v1/apps/{app_id}` | 更新后清除智能体缓存 |
| APP-05 | 支持删除应用 | P3 | `DELETE /v1/apps/{app_id}` | 同时清除缓存 |
| APP-06 | 支持应用激活/停用 | P2 | `POST /v1/apps/{app_id}/activate` | 状态变更正确 |
| APP-07 | 应用配置持久化 | P2 | - | 重启后配置不丢失 |
| APP-08 | 支持应用级模型覆盖 | P3 | - | 不同应用可使用不同模型 |
| APP-09 | 智能体实例缓存 | P2 | - | 相同配置复用实例，配置变更后自动刷新 |

---

## 5. 会话管理

### 5.1 功能概述

利用上游 DeepAgent 的 `Checkpointer` 和 `Store` 接口，实现会话状态持久化和多轮对话管理。

### 5.2 会话数据模型

```python
class Session(BaseModel):
    """会话"""
    session_id: str                      # 会话唯一标识（自动生成：sess_{uuid12}）
    app_id: str                          # 所属应用
    user_id: str                         # 用户标识
    title: str = ""                      # 会话标题
    status: str = "active"               # 状态：active/archived/deleted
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

### 5.3 会话持久化

#### 5.3.1 Checkpointer 集成

使用 LangGraph 的 Checkpointer 接口持久化会话状态：

```python
# 开发环境：SQLite
from langgraph.checkpoint.sqlite import SqliteSaver
checkpointer = SqliteSaver.from_conn_string("data/sessions.db")

# 生产环境：PostgreSQL
from langgraph.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver.from_conn_string(DATABASE_URL)
```

#### 5.3.2 session_id 与 Checkpointer 映射

```text
session_id → thread_id (Checkpointer)
  │
  ├── checkpoint_1: [user_msg_1, assistant_msg_1]
  ├── checkpoint_2: [user_msg_2, assistant_msg_2, tool_call, tool_result]
  └── checkpoint_N: [user_msg_N, assistant_msg_N]
```

每次对话交互自动创建 checkpoint，支持会话恢复和历史回溯。

#### 5.3.3 Store 集成

使用 LangGraph 的 Store 接口存储跨会话的长期状态：

```python
# 开发环境：SQLite
from langgraph.store.sqlite import SqliteStore
store = SqliteStore.from_conn_string("data/state.db")

# 生产环境：PostgreSQL
from langgraph.store.postgres import PostgresStore
store = PostgresStore.from_conn_string(DATABASE_URL)
```

### 5.4 会话管理器

```python
class SessionManager:
    """会话管理器"""
    
    def __init__(self, db_path="data/sessions.db"):
        # SQLite 存储会话元数据和消息
    
    def create_session(self, app_id, user_id="", title="", metadata=None) -> Session
    def get_session(self, session_id) -> Optional[Session]
    def list_sessions(self, user_id=None, app_id=None, status=None, limit=20, offset=0) -> list[Session]
    def delete_session(self, session_id) -> bool
    def archive_session(self, session_id) -> Optional[Session]
    def add_message(self, session_id, role, content, tool_calls=None, ...) -> Message
    def get_messages(self, session_id, limit=50, order="asc") -> list[Message]
```

### 5.5 上下文管理

#### 5.5.1 上下文窗口策略

| 策略 | 说明 | 适用场景 | 实现方式 |
|---|---|---|---|
| 全量传递 | 传递所有历史消息 | 短对话（< 20 轮） | Checkpointer 默认行为 |
| 滑动窗口 | 只传递最近 N 轮消息 | 一般对话 | `_message_eviction` 中间件 |
| 摘要压缩 | 压缩历史为摘要 | 长对话 | `SummarizationMiddleware` |
| 溢出裁剪 | Token 超限时裁剪 | 超长对话 | `_overflow_clip` 中间件 |

#### 5.5.2 上下文压缩（P3）

利用上游 `SummarizationMiddleware` 自动压缩长对话：

```python
from deepagents.middleware.summarization import SummarizationMiddleware

summ = SummarizationMiddleware(
    model=model,
    backend=backend,
    trigger=("fraction", 0.85),    # 上下文使用率达到 85% 时触发
    keep=("fraction", 0.10),       # 保留最近 10% 的消息
)

agent = create_deep_agent(
    model=model,
    middleware=[summ],
    checkpointer=checkpointer,
)
```

压缩后的历史消息存储为 Markdown 文件：`/conversation_history/{thread_id}.md`

### 5.6 需求清单

| 编号 | 需求 | 优先级 | 接口 | 验收标准 |
|---|---|---|---|---|
| SES-01 | 支持创建会话 | P2 | `POST /v1/sessions` | 返回 session_id，状态为 active |
| SES-02 | 支持查询会话列表 | P2 | `GET /v1/sessions` | 支持 user_id/app_id/status 过滤 |
| SES-03 | 支持查询会话详情 | P2 | `GET /v1/sessions/{session_id}` | 返回完整会话信息 |
| SES-04 | 支持删除会话 | P3 | `DELETE /v1/sessions/{session_id}` | 同时删除消息记录 |
| SES-05 | 支持会话历史查询 | P2 | `GET /v1/sessions/{session_id}/messages` | 支持 limit/order 参数 |
| SES-06 | 支持会话状态持久化 | P2 | - | 通过 Checkpointer 实现，重启后可恢复 |
| SES-07 | 支持上下文窗口管理 | P2 | - | 滑动窗口策略正常工作 |
| SES-08 | 支持会话归档 | P3 | `POST /v1/sessions/{session_id}/archive` | 状态变为 archived |
| SES-09 | 支持跨会话长期记忆 | P3 | - | 通过 Store 实现 |
| SES-10 | 支持上下文压缩 | P3 | - | 长对话自动摘要，不丢失关键信息 |
| SES-11 | 会话标题自动生成 | P3 | - | 根据首条消息自动生成标题 |

---

## 6. 记忆系统

### 6.1 功能概述

利用上游 `MemoryMiddleware` 实现短期记忆（会话内）和长期记忆（跨会话）。

### 6.2 记忆类型

| 类型 | 存储位置 | 生命周期 | 说明 | 实现方式 |
|---|---|---|---|---|
| 短期记忆 | Checkpointer | 会话内 | 当前对话上下文，自动管理 | LangGraph checkpoint |
| 长期记忆 | AGENTS.md 文件 / Store | 跨会话持久 | 用户偏好、知识积累 | `MemoryMiddleware` |
| 工作记忆 | Agent State | 任务内 | 当前任务的中间结果 | LangGraph state |

### 6.3 长期记忆实现

```python
# 通过 MemoryMiddleware 注入长期记忆
from deepagents.middleware.memory import MemoryMiddleware
from deepagents.backends.filesystem import FilesystemBackend

backend = FilesystemBackend(root_dir="/data")

middleware = MemoryMiddleware(
    backend=backend,
    sources=[
        "/memory/user_preferences.md",    # 用户偏好
        "/memory/domain_knowledge.md",    # 领域知识
    ],
)

agent = create_deep_agent(
    model=model,
    middleware=[middleware],
)
```

记忆文件为 AGENTS.md 格式，内容注入到系统提示中。HTML 注释会被自动剥离。

### 6.4 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| MEM-01 | 支持短期记忆（会话内上下文） | P2 | Checkpointer 自动管理，多轮对话上下文正确 |
| MEM-02 | 支持长期记忆文件 | P2 | 配置记忆路径后，系统提示中包含记忆内容 |
| MEM-03 | 支持记忆读写 API | P3 | `GET/PUT /v1/memory/{key}` 可读写记忆 |
| MEM-04 | 支持按用户隔离记忆 | P3 | 不同用户记忆独立存储 |

---

## 7. 聊天接口与流式响应

### 7.1 聊天接口扩展

在现有 `/v1/chat/completions` 基础上扩展 `session_id` 和 `app_id` 参数：

```json
// 请求
{
    "model": "max01",
    "session_id": "sess_abc123",
    "app_id": "app_travel",
    "messages": [
        {"role": "user", "content": "帮我查一下北京到上海的火车票"}
    ],
    "stream": false
}

// 响应
{
    "id": "req_xyz789",
    "session_id": "sess_abc123",
    "object": "chat.completion",
    "created": 1754300000,
    "model": "max01",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "好的，我来帮您查询..."},
            "finish_reason": "stop"
        }
    ],
    "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}
}
```

### 7.2 流式响应（SSE）

#### 7.2.1 请求格式

```json
{
    "model": "max01",
    "session_id": "sess_abc123",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": true
}
```

#### 7.2.2 SSE 响应格式

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
X-Request-Id: req_xyz789

data: {"id":"req_xyz789","object":"chat.completion.chunk","created":1754300000,"model":"max01","choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}]}

data: {"id":"req_xyz789","object":"chat.completion.chunk","created":1754300000,"model":"max01","choices":[{"index":0,"delta":{"content":"你"},"finish_reason":null}]}

data: {"id":"req_xyz789","object":"chat.completion.chunk","created":1754300000,"model":"max01","choices":[{"index":0,"delta":{"content":"好"},"finish_reason":null}]}

data: {"id":"req_xyz789","object":"chat.completion.chunk","created":1754300000,"model":"max01","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]
```

#### 7.2.3 流式实现要点

| 要点 | 说明 |
|---|---|
| 协议 | Server-Sent Events (SSE) |
| Content-Type | `text/event-stream` |
| 结束标记 | `data: [DONE]` |
| 心跳 | 每 15 秒发送 `: keepalive` 注释 |
| 错误处理 | 流中断时发送 `event: error` + `data: {"error": "..."}` |
| Trace | 流式响应同样创建 `agent.run` 和 `gen_ai.chat` Span |
| 会话记录 | 流完成后将完整响应写入 SessionManager |

#### 7.2.4 流式与工具调用

当智能体在流式响应中调用工具时：

```text
data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_abc","function":{"name":"query_train_tickets","arguments":"{\"from\":\"北京\""},"type":"function"}]}}]}

data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":",\"to\":\"上海\",\"date\":\"2026-08-05\"}"}}]}}]}
```

工具调用完成后，智能体继续流式输出最终回复。

### 7.3 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| CHAT-01 | 支持 session_id 参数 | P2 | 传入 session_id 时自动加载历史上下文 |
| CHAT-02 | 支持 app_id 参数 | P2 | 传入 app_id 时使用对应应用配置 |
| CHAT-03 | 支持流式响应 | P2 | `stream: true` 返回 SSE 流 |
| CHAT-04 | 流式响应包含工具调用 | P2 | 工具调用参数增量输出 |
| CHAT-05 | 流式响应心跳 | P3 | 长时间无输出时发送 keepalive |
| CHAT-06 | 流式响应错误处理 | P2 | 流中断时发送 error 事件 |
| CHAT-07 | 流式响应写入会话 | P2 | 流完成后完整响应记录到 SessionManager |

---

## 8. MCP 工具对接

### 8.1 对接方式

DeepAgent 通过标准 MCP Streamable HTTP 协议与 AI 网关对接：

```text
MCP endpoint: http://127.0.0.1:8080/mcp-servers/{service-id}
Transport: Streamable HTTP (POST + GET)
Payload: JSON-RPC 2.0
Methods: initialize, notifications/initialized, tools/list, tools/call
```

### 8.2 MCP 配置

MCP 服务配置由平台下发，不手工写入 `.mcp.json`：

```json
{
  "mcpServers": {
    "travel-tools": {
      "type": "http",
      "url": "http://127.0.0.1:8080/mcp-servers/12306http",
      "headers": {
        "Authorization": "Bearer ${AGENT_RUNTIME_TOKEN}",
        "X-Agent-Run-Id": "${AGENT_RUN_ID}"
      }
    }
  }
}
```

### 8.3 工具发现与调用流程

```text
1. initialize        → 协议握手，协商版本和能力
2. notifications/initialized → 确认初始化完成
3. tools/list        → 获取可用工具目录
4. tools/call        → 调用具体工具
```

### 8.4 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| MCP-01 | 标准 MCP Streamable HTTP 连接 | P2 | 完成 initialize/list/call 全流程 |
| MCP-02 | 工具目录发现 | P2 | tools/list 返回可用工具列表 |
| MCP-03 | 工具调用 | P2 | tools/call 执行工具并返回结果 |
| MCP-04 | 工具调用 Trace | P2 | 每次调用创建 mcp.tools.call Span |
| MCP-05 | 工具错误分类处理 | P2 | 根据错误码执行对应重试/降级策略 |

---

## 9. 可观测性与 Trace

### 9.1 Trace 调用链

```text
agent.run                          ← 根 Span，一次智能体运行
├─ agent.plan                      ← 任务规划（可选）
├─ gen_ai.chat                     ← 模型推理
│  └─ higress.ai.route             ← 网关路由（网关侧）
│     └─ provider.request          ← 上游模型请求
├─ mcp.tools.list                  ← 工具发现
├─ mcp.tools.call                  ← 工具调用
│  └─ higress.mcp.policy           ← 策略执行（网关侧）
│     └─ higress.mcp.adapter       ← 协议适配
│        └─ upstream.http          ← 上游工具请求
└─ agent.summarize                 ← 上下文压缩（可选）
```

### 9.2 请求头契约

| Header | 来源 | 处理规则 |
|---|---|---|
| `traceparent` | 智能体平台或 DeepAgent | 原样透传；缺失由 DeepAgent 创建根 Trace |
| `tracestate` | 智能体平台或 DeepAgent | 原样透传 |
| `X-Agent-Run-Id` | 智能体平台 | 标识一次 Agent 运行，用于日志关联 |
| `X-Agent-Platform` | 智能体平台 | 标识调用来源平台 |
| `X-Agent-Application-Id` | 智能体平台 | 标识具体智能体应用 |
| `X-Request-Id` | DeepAgent | 始终生成并回写响应 |

### 9.3 Span 属性

| Span 名称 | 必填属性 |
|---|---|
| `agent.run` | `agent.platform`, `agent.application_id`, `agent.id`, `agent.run_id`, `tenant.id` |
| `gen_ai.chat` | `gen_ai.request.model`, `provider.name`, `token.input`, `token.output`, `cost.amount` |
| `mcp.tools.list` | `mcp.service_id`, `mcp.protocol`, `mcp.catalog_version` |
| `mcp.tools.call` | `mcp.service_id`, `mcp.tool_name`, `tool_call_id`, `policy.decision` |

### 9.4 禁止写入 Trace 的内容

- API Key、Authorization、Cookie
- Prompt 完整内容、完整模型响应
- 完整工具参数（只记录字段名、长度、摘要 hash）
- 手机号、身份证等个人数据

### 9.5 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| TRACE-01 | traceparent 透传 | P2 | 上游传入的 traceparent 原样透传到 AI 网关 |
| TRACE-02 | agent.run Span | P2 | 每次请求创建根 Span，包含业务身份属性 |
| TRACE-03 | gen_ai.chat Span | P2 | 模型调用创建子 Span，记录 Token 消耗 |
| TRACE-04 | mcp.tools.call Span | P2 | 工具调用创建子 Span，记录工具名和策略决策 |
| TRACE-05 | X-Request-Id 回写 | P2 | 响应头包含 X-Request-Id |
| TRACE-06 | OTLP 导出 | P2 | Span 正确导出到 OTLP endpoint |

---

## 10. 错误处理与容错

### 10.1 错误分类

| 错误类别 | 网关响应码 | DeepAgent 行为 | 重试策略 |
|---|---|---|---|
| 协议不兼容 | `MCP_PROTOCOL_UNSUPPORTED` | 标记服务不可用，提示用户 | 不重试 |
| 鉴权失败 | `MCP_AUTH_DENIED` | 提示刷新凭证 | 不重试 |
| 策略拒绝 | `MCP_POLICY_DENIED` | 选择其他工具或请求人工审批 | 不绕过 |
| 限流 | `MCP_RATE_LIMITED` | 按 `retry_after_ms` 有界重试 | 最多 3 次，指数退避 |
| 上游超时 | `MCP_UPSTREAM_TIMEOUT` | 按工具幂等性决定是否重试 | 幂等工具重试 1 次 |
| 模型路由失败 | `AI_ROUTE_UNAVAILABLE` | 使用候选模型或终止 | 不重试 |

### 10.2 重试策略

```python
# 指数退避重试
MAX_RETRIES = 3
BASE_DELAY = 1.0      # 秒
MAX_DELAY = 30.0       # 秒
BACKOFF_FACTOR = 2.0   # 退避因子

def retry_with_backoff(func, max_retries=3):
    for attempt in range(max_retries):
        try:
            return func()
        except RetryableError as e:
            if attempt == max_retries - 1:
                raise
            delay = min(BASE_DELAY * (BACKOFF_FACTOR ** attempt), MAX_DELAY)
            time.sleep(delay)
```

### 10.3 降级策略

| 场景 | 降级方式 |
|---|---|
| 子智能体调用失败 | 主智能体直接处理 |
| MCP 工具不可用 | 返回工具不可用提示，建议替代方案 |
| 模型调用超时 | 返回超时错误，保留已生成内容 |
| Checkpointer 故障 | 降级为无状态模式（不支持多轮） |
| OTLP 导出失败 | 本地缓存，不影响主流程 |

### 10.4 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| ERR-01 | 错误分类 | P2 | 6 类错误正确识别 |
| ERR-02 | 指数退避重试 | P2 | 限流和超时场景按策略重试 |
| ERR-03 | 降级处理 | P2 | 子智能体/工具故障时主流程不中断 |
| ERR-04 | 错误信息可读 | P2 | 返回用户可读的错误说明和建议操作 |

---

## 11. API 接口设计

### 11.1 接口总览

| 模块 | 接口 | 方法 | 说明 | 优先级 |
|---|---|---|---|---|
| 健康检查 | `/health` | GET | 健康检查 | P1 |
| 聊天 | `/v1/chat/completions` | POST | 聊天完成（支持流式） | P2 |
| 应用管理 | `/v1/apps` | POST | 创建应用 | P2 |
| | `/v1/apps` | GET | 查询应用列表 | P2 |
| | `/v1/apps/{app_id}` | GET | 查询应用详情 | P2 |
| | `/v1/apps/{app_id}` | PUT | 更新应用配置 | P2 |
| | `/v1/apps/{app_id}` | DELETE | 删除应用 | P3 |
| | `/v1/apps/{app_id}/activate` | POST | 激活应用 | P2 |
| | `/v1/apps/{app_id}/deactivate` | POST | 停用应用 | P2 |
| 会话管理 | `/v1/sessions` | POST | 创建会话 | P2 |
| | `/v1/sessions` | GET | 查询会话列表 | P2 |
| | `/v1/sessions/{session_id}` | GET | 查询会话详情 | P2 |
| | `/v1/sessions/{session_id}` | DELETE | 删除会话 | P3 |
| | `/v1/sessions/{session_id}/messages` | GET | 查询历史消息 | P2 |
| | `/v1/sessions/{session_id}/archive` | POST | 归档会话 | P3 |
| 记忆管理 | `/v1/memory/{key}` | GET | 读取记忆 | P3 |
| | `/v1/memory/{key}` | PUT | 写入记忆 | P3 |
| | `/v1/memory` | GET | 列出记忆 | P3 |
| MCP | `/mcp` | POST | MCP 端点 | P2 |

### 11.2 通用响应格式

**成功响应**

```json
{
    "status": "ok",
    "data": { ... }
}
```

**列表响应**

```json
{
    "total": 10,
    "items": [ ... ]
}
```

**错误响应**

```json
{
    "error": {
        "code": "APP_NOT_FOUND",
        "message": "Application app_xxx not found",
        "details": {}
    }
}
```

### 11.3 错误码定义

| HTTP 状态码 | 错误码 | 说明 |
|---|---|---|
| 400 | `INVALID_REQUEST` | 请求参数无效 |
| 400 | `INVALID_JSON` | 请求体 JSON 格式错误 |
| 401 | `AUTH_REQUIRED` | 缺少认证凭证 |
| 401 | `AUTH_INVALID` | 认证凭证无效 |
| 403 | `FORBIDDEN` | 无权访问 |
| 404 | `APP_NOT_FOUND` | 应用不存在 |
| 404 | `SESSION_NOT_FOUND` | 会话不存在 |
| 404 | `MESSAGE_NOT_FOUND` | 消息不存在 |
| 409 | `APP_ALREADY_EXISTS` | 应用已存在 |
| 409 | `SESSION_CONFLICT` | 会话冲突 |
| 422 | `VALIDATION_ERROR` | 参数校验失败 |
| 429 | `RATE_LIMITED` | 请求过于频繁 |
| 500 | `INTERNAL_ERROR` | 内部错误 |
| 502 | `UPSTREAM_ERROR` | 上游服务错误 |
| 503 | `SERVICE_UNAVAILABLE` | 服务不可用 |
| 504 | `UPSTREAM_TIMEOUT` | 上游服务超时 |

### 11.4 接口详细定义

#### 11.4.1 创建应用

```http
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
    "skills": ["/skills/travel-assistant/"],
    "memory_enabled": true,
    "max_turns": 50,
    "temperature": 0.7,
    "timeout": 120
}

// 响应 201
{
    "app_id": "app_a1b2c3d4",
    "name": "旅行助手",
    "description": "帮助用户规划旅行、查询交通和住宿",
    "system_prompt": "你是一个旅行助手...",
    "model": "max01",
    "tools": ["query_train_tickets", "query_hotels", "query_weather"],
    "subagents": [...],
    "skills": ["/skills/travel-assistant/"],
    "memory_enabled": true,
    "max_turns": 50,
    "temperature": 0.7,
    "timeout": 120,
    "status": "created",
    "metadata": {},
    "created_at": "2026-08-04T10:00:00Z",
    "updated_at": "2026-08-04T10:00:00Z"
}
```

#### 11.4.2 聊天完成（非流式）

```http
POST /v1/chat/completions
Content-Type: application/json
traceparent: 00-trace-id-span-id-01
X-Agent-Run-Id: run_abc123
X-Agent-Application-Id: app_travel

{
    "model": "max01",
    "session_id": "sess_abc123",
    "app_id": "app_travel",
    "messages": [
        {"role": "user", "content": "帮我查一下北京到上海的火车票"}
    ],
    "stream": false
}

// 响应 200
// Headers: X-Request-Id: req_xyz789, traceparent: 00-...
{
    "id": "req_xyz789",
    "session_id": "sess_abc123",
    "object": "chat.completion",
    "created": 1754300000,
    "model": "max01",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "好的，我来帮您查询..."},
            "finish_reason": "stop"
        }
    ],
    "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}
}
```

#### 11.4.3 聊天完成（流式）

```http
POST /v1/chat/completions
Content-Type: application/json

{
    "model": "max01",
    "session_id": "sess_abc123",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": true
}

// 响应 200
// Content-Type: text/event-stream
data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{"content":"你"},"index":0}]}

data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{"content":"好"},"index":0}]}

data: {"id":"req_1","object":"chat.completion.chunk","choices":[{"delta":{},"finish_reason":"stop","index":0}]}

data: [DONE]
```

#### 11.4.4 创建会话

```http
POST /v1/sessions
Content-Type: application/json

{
    "app_id": "app_travel",
    "user_id": "user_001",
    "title": "北京到上海的旅行规划"
}

// 响应 201
{
    "session_id": "sess_a1b2c3d4e5f6",
    "app_id": "app_travel",
    "user_id": "user_001",
    "title": "北京到上海的旅行规划",
    "status": "active",
    "message_count": 0,
    "metadata": {},
    "created_at": "2026-08-04T10:00:00Z",
    "updated_at": "2026-08-04T10:00:00Z"
}
```

#### 11.4.5 查询会话消息

```http
GET /v1/sessions/sess_a1b2c3d4e5f6/messages?limit=50&order=asc

// 响应 200
{
    "session_id": "sess_a1b2c3d4e5f6",
    "total": 4,
    "messages": [
        {"role": "user", "content": "帮我查一下北京到上海的火车票", "timestamp": "...", "token_count": 0},
        {"role": "assistant", "content": "好的，我来帮您查询...", "timestamp": "...", "token_count": 50},
        {"role": "assistant", "content": "查询结果如下...", "tool_calls": [...], "timestamp": "...", "token_count": 100},
        {"role": "tool", "content": "G123次列车...", "tool_call_id": "call_abc", "timestamp": "...", "token_count": 0}
    ]
}
```

---

## 12. 数据模型与数据库设计

### 12.1 开发环境：SQLite

开发环境使用 SQLite 存储会话元数据和消息，Checkpointer 和 Store 也使用 SQLite。

```text
data/
├── apps.json              # 应用配置（JSON 文件）
├── sessions.db            # 会话和消息（SQLite）
├── checkpointer.db        # LangGraph Checkpointer（SQLite）
└── store.db               # LangGraph Store（SQLite）
```

### 12.2 数据库表设计

#### sessions 表

```sql
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL,
    user_id TEXT NOT NULL DEFAULT '',
    title TEXT DEFAULT '',
    status TEXT DEFAULT 'active' CHECK(status IN ('active', 'archived', 'deleted')),
    message_count INTEGER DEFAULT 0,
    metadata TEXT,                          -- JSON 格式
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_sessions_user ON sessions(user_id);
CREATE INDEX idx_sessions_app ON sessions(app_id);
CREATE INDEX idx_sessions_status ON sessions(status);
CREATE INDEX idx_sessions_updated ON sessions(updated_at DESC);
```

#### messages 表

```sql
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT,
    tool_calls TEXT,                        -- JSON 格式
    tool_call_id TEXT DEFAULT '',
    token_count INTEGER DEFAULT 0,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_messages_session ON messages(session_id);
CREATE INDEX idx_messages_timestamp ON messages(session_id, timestamp);
```

### 12.3 生产环境：PostgreSQL 迁移

生产环境迁移到 PostgreSQL 时，需要：

1. **Checkpointer 迁移**：`SqliteSaver` → `PostgresSaver`
2. **Store 迁移**：`SqliteStore` → `PostgresStore`
3. **会话数据迁移**：编写迁移脚本，将 SQLite 数据导入 PostgreSQL
4. **应用配置迁移**：`apps.json` → PostgreSQL `apps` 表

PostgreSQL 表结构在 SQLite 基础上增加：

```sql
-- 增加 UUID 类型支持
-- 增加 JSONB 类型替代 TEXT 存储 JSON
-- 增加连接池配置
-- 增加读写分离支持
```

### 12.4 数据保留策略

| 数据类型 | 保留策略 | 说明 |
|---|---|---|
| 应用配置 | 永久保留（软删除） | 删除后标记 status=deleted |
| 活跃会话 | 永久保留 | 定期归档不活跃会话 |
| 归档会话 | 保留 90 天 | 超期后删除消息内容，保留元数据 |
| 消息记录 | 跟随会话 | 会话删除时级联删除 |
| Checkpoint | 保留最近 50 个 | 自动清理旧 checkpoint |

---

## 13. 安全要求

### 13.1 认证与授权

| 要求 | 说明 |
|---|---|
| API 认证 | 所有接口需要 Bearer Token 认证 |
| 身份透传 | 透传 `Authorization` 头到 AI 网关 |
| 业务身份 | 验证 `X-Agent-*` 头仅来自可信入口 |
| 最小权限 | 每个应用只能访问配置的工具和子智能体 |

### 13.2 数据安全

| 要求 | 说明 |
|---|---|
| 敏感信息不入库 | API Key、Token 不存储到数据库 |
| 敏感信息不入 Trace | Prompt、完整响应、API Key 不写入 Span |
| 日志脱敏 | 日志中不输出完整的 API Key 和用户数据 |
| 传输加密 | 生产环境使用 HTTPS |

### 13.3 输入校验

| 要求 | 说明 |
|---|---|
| 参数校验 | 所有输入参数进行类型和范围校验 |
| 长度限制 | 消息内容最大 100KB |
| 频率限制 | 单用户每分钟最多 60 次请求 |
| SQL 注入防护 | 使用参数化查询 |

---

## 14. 性能要求

### 14.1 响应时间

| 接口 | 目标 | 说明 |
|---|---|---|
| `/health` | < 10ms | 健康检查 |
| `/v1/apps` (列表) | < 50ms | 不含智能体创建 |
| `/v1/sessions` (列表) | < 50ms | 数据库查询 |
| `/v1/chat/completions` | < 2s (首 Token) | 不含模型推理时间 |
| `/v1/chat/completions` (流式) | < 500ms (首 chunk) | 首个 SSE 事件 |

### 14.2 并发能力

| 指标 | 目标 |
|---|---|
| 并发请求数 | 100 |
| 单请求最大对话轮次 | 50 |
| 单应用最大子智能体数 | 10 |
| 单会话最大消息数 | 10000 |

### 14.3 资源限制

| 资源 | 限制 |
|---|---|
| 内存 | 单实例最大 2GB |
| 智能体缓存 | 最大 50 个实例 |
| 数据库连接 | 最大 20 个连接 |
| 消息队列 | 最大 1000 条待处理 |

---

## 15. 部署配置

### 15.1 端口分配

| 服务 | 端口 | 说明 |
|---|---|---|
| Agent API | 18800 | FastAPI 主服务 |
| MCP Endpoint | 18801 | MCP 端点（如需独立部署） |
| Sandbox | 18802 | 沙箱服务 |

### 15.2 环境变量

```bash
# AI Model Configuration
MODEL_BASE_URL=http://127.0.0.1:8080/max01/v1
MODEL_API_KEY=dzyxwyk1234123124
MODEL_NAME=max01

# MCP Configuration
MCP_GATEWAY_URL=http://127.0.0.1:8080/mcp-servers/12306http

# OpenTelemetry Configuration
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_SERVICE_NAME=deepagent

# Server Configuration
AGENT_API_PORT=18800
LOG_LEVEL=INFO

# Proxy Bypass
NO_PROXY=127.0.0.1,localhost
```

### 15.3 Docker Compose 部署

```yaml
version: "3.8"
services:
  deepagent:
    build: ./deepagents/libs/deepagents
    ports:
      - "18800:18800"
    environment:
      - MODEL_BASE_URL=${MODEL_BASE_URL}
      - MODEL_API_KEY=${MODEL_API_KEY}
      - MODEL_NAME=${MODEL_NAME}
      - MCP_GATEWAY_URL=${MCP_GATEWAY_URL}
      - OTEL_EXPORTER_OTLP_ENDPOINT=${OTEL_EXPORTER_OTLP_ENDPOINT}
      - NO_PROXY=127.0.0.1,localhost
    volumes:
      - ./data:/app/data
      - ./skills:/app/skills
      - ./memory:/app/memory
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:18800/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### 15.4 目录结构

```text
deepagents/
├── data/                    # 数据目录
│   ├── apps.json            # 应用配置
│   ├── sessions.db          # 会话数据库
│   ├── checkpointer.db      # Checkpointer 数据库
│   └── store.db             # Store 数据库
├── skills/                  # 技能目录
│   ├── travel-assistant/
│   │   └── SKILL.md
│   └── code-review/
│       └── SKILL.md
├── memory/                  # 记忆目录
│   ├── default.md
│   └── user_preferences.md
├── config/                  # 配置目录
│   └── otel-collector-config.yaml
├── scripts/                 # 脚本目录
│   ├── start.sh
│   ├── verify.sh
│   └── e2e_test.py
└── libs/deepagents/         # 上游 DeepAgent 源码
```

---

## 16. 测试策略

### 16.1 测试层次

| 层次 | 范围 | 工具 | 覆盖率目标 |
|---|---|---|---|
| 单元测试 | 单个模块/函数 | pytest | 80% |
| 集成测试 | 模块间交互 | pytest + httpx | 关键路径 100% |
| E2E 测试 | 端到端调用链 | pytest + httpx | 核心场景 100% |
| 性能测试 | 并发、延迟 | locust | 满足性能指标 |

### 16.2 单元测试

| 模块 | 测试内容 |
|---|---|
| `AppManager` | 创建/查询/更新/删除/激活/停用应用 |
| `SessionManager` | 创建/查询/删除/归档会话，添加/查询消息 |
| `AgentFactory` | 从 AppConfig 创建智能体，缓存管理 |
| `error_handler` | 错误分类、重试逻辑 |

### 16.3 集成测试

| 场景 | 验证内容 |
|---|---|
| 应用创建 → 激活 → 聊天 | 完整应用生命周期 |
| 会话创建 → 多轮对话 → 历史查询 | 会话持久化和上下文加载 |
| 子智能体委派 → 结果汇总 | 多智能体协作 |
| 技能加载 → 系统提示注入 | 技能系统 |
| 流式请求 → SSE 接收 | 流式响应完整性 |

### 16.4 E2E 测试

| 场景 | 验证内容 |
|---|---|
| 健康检查 | `/health` 返回 200 |
| 模型调用 | 经 AI 网关调用模型，返回正确响应 |
| MCP 工具列表 | `tools/list` 返回工具目录 |
| MCP 工具调用 | `tools/call` 执行工具并返回结果 |
| Trace 传播 | `traceparent` 正确透传 |
| 完整流程 | 创建应用 → 创建会话 → 多轮对话 → 查询历史 |

### 16.5 需求清单

| 编号 | 需求 | 优先级 | 验收标准 |
|---|---|---|---|
| TEST-01 | 单元测试覆盖核心模块 | P2 | AppManager/SessionManager/AgentFactory 覆盖率 > 80% |
| TEST-02 | 集成测试覆盖关键路径 | P2 | 应用/会话/聊天完整流程 |
| TEST-03 | E2E 测试验证端到端 | P2 | 包含 AI 网关的真实调用 |
| TEST-04 | 性能测试验证并发 | P3 | 100 并发无错误 |

---

## 17. 开发计划

### 17.1 P2 阶段（核心功能）✅ 已完成

| 序号 | 任务 | 依赖 | 交付物 | 状态 |
|---|---|---|---|---|
| P2-01 | 应用管理器（AppManager） | - | `app_manager.py` + 单元测试 | ✅ 完成 |
| P2-02 | 智能体工厂（AgentFactory） | P2-01 | `agent_factory.py` + 单元测试 | ✅ 完成 |
| P2-03 | 会话管理器（SessionManager） | - | `session_manager.py` + 单元测试 | ✅ 完成 |
| P2-04 | 数据模型定义（models.py） | - | `models.py` | ✅ 完成 |
| P2-05 | 扩展 server.py 支持新接口 | P2-01~04 | 应用管理 + 会话管理 API | ✅ 完成 |
| P2-06 | 聊天接口扩展 session_id/app_id | P2-05 | 多轮对话支持 | ✅ 完成 |
| P2-07 | 流式响应（SSE） | P2-06 | `stream: true` 支持 | ✅ 完成 |
| P2-08 | Checkpointer 集成 | P2-03 | 会话状态持久化 | ✅ 完成 |
| P2-09 | 集成测试 | P2-05~08 | 应用/会话/聊天完整流程测试 | ✅ 完成 |
| P2-10 | E2E 测试更新 | P2-09 | 端到端验证脚本 | ✅ 完成 |
| P2-11 | 文档更新 | P2-01~10 | API 文档、部署文档 | ✅ 完成 |

**P2 阶段交付成果：**
- 74 个测试用例全部通过（50 单元测试 + 24 集成测试）
- 完整的应用生命周期管理（创建、激活、停用、删除）
- 完整的会话管理（创建、多轮对话、历史查询、归档）
- 多轮对话支持（session_id + app_id）
- 流式响应支持（SSE）
- 会话状态持久化（SqliteSaver checkpointer）
- OpenTelemetry 追踪集成
- E2E 验证脚本更新

### 17.2 P3 阶段（高级功能）

| 序号 | 任务 | 依赖 | 交付物 |
|---|---|---|---|
| P3-01 | 异步子智能体支持 | P2-02 | AsyncSubAgent 集成 |
| P3-02 | 编译子智能体支持 | P2-02 | CompiledSubAgent 集成 |
| P3-03 | 上下文压缩（SummarizationMiddleware） | P2-08 | 长对话自动摘要 |
| P3-04 | 记忆系统完善 | P2-02 | MemoryMiddleware 集成 + 记忆 API |
| P3-05 | 应用模板 | P2-01 | 预置常用场景应用模板 |
| P3-06 | PostgreSQL 迁移 | P2-08 | 生产级数据库支持 |
| P3-07 | 会话标题自动生成 | P2-03 | 根据首条消息自动生成标题 |
| P3-08 | 性能测试与优化 | P2-09 | 100 并发压测 |

---

## 18. 验收标准

### 18.1 P2 阶段验收标准

| 编号 | 验收项 | 验收条件 | 验证方式 |
|---|---|---|---|
| AC-01 | 应用管理完整流程 | 创建 → 查询 → 更新 → 激活 → 聊天 → 停用 → 删除，全流程无错误 | 集成测试 |
| AC-02 | 会话管理完整流程 | 创建 → 多轮对话 → 历史查询 → 归档 → 删除，全流程无错误 | 集成测试 |
| AC-03 | 智能体工厂正确创建实例 | AppConfig 正确映射到 create_deep_agent 参数 | 单元测试 |
| AC-04 | 流式响应正常工作 | `stream: true` 返回 SSE 流，内容完整，结束标记正确 | E2E 测试 |
| AC-05 | 会话状态持久化 | 服务重启后会话上下文可恢复 | E2E 测试 |
| AC-06 | Trace 正确传播 | 从请求头到响应头，traceparent 完整透传 | E2E 测试 |
| AC-07 | 错误处理正确 | 6 类错误正确识别，重试策略按预期执行 | 单元测试 |
| AC-08 | 子智能体委派 | 主智能体可通过 task 工具委派子任务并汇总结果 | 集成测试 |
| AC-09 | 技能加载 | 配置技能路径后，智能体系统提示中包含技能描述 | 集成测试 |
| AC-10 | 端到端验证通过 | 完整 E2E 测试套件全部通过 | E2E 测试 |

### 18.2 P3 阶段验收标准

| 编号 | 验收项 | 验收条件 | 验证方式 |
|---|---|---|---|
| AC-11 | 异步子智能体 | 主智能体可启动后台任务并查询结果 | 集成测试 |
| AC-12 | 上下文压缩 | 超过 50 轮对话后自动摘要，关键信息不丢失 | E2E 测试 |
| AC-13 | 记忆系统 | 长期记忆正确注入，跨会话持久化 | 集成测试 |
| AC-14 | PostgreSQL 支持 | 生产环境使用 PostgreSQL，数据完整性无丢失 | E2E 测试 |
| AC-15 | 性能达标 | 100 并发请求，错误率 < 1%，P95 延迟 < 5s | 性能测试 |

### 18.3 通用验收标准

| 编号 | 验收项 | 验收条件 |
|---|---|---|
| AC-16 | 代码质量 | 核心模块单元测试覆盖率 > 80% |
| AC-17 | 文档完整 | API 文档、部署文档、故障排查指南齐全 |
| AC-18 | 安全合规 | 敏感信息不入 Trace/日志/数据库 |
| AC-19 | 对接联调 | 与 AI 网关完成真实闭环，至少一次模型调用和一次 MCP 工具调用 |
| AC-20 | 可观测性 | 从 agent_run_id 可定位完整 Trace、模型成本、工具结果与策略决策 |

---

## 附录

### A. 相关文档

- 开源部署需求文档：`DeepAgent开源部署需求文档.md`
- 对接联调方案：`对接联调方案.md`
- 智能体指令集：`AGENTS.md`
- 配置变更记录：`CONFIG_CHANGELOG.md`
- 上游扩展需求文档：`DeepAgent智能体编排扩展需求文档.md`

### B. 术语表

| 术语 | 说明 |
|---|---|
| DeepAgent | 基于 LangGraph 的智能体编排框架 |
| LangGraph | LangChain 的有状态多智能体图框架 |
| Checkpointer | LangGraph 会话状态持久化接口 |
| Store | LangGraph 跨会话状态存储接口 |
| SubAgent | 子智能体，由主智能体通过 task 工具委派 |
| MCP | Model Context Protocol，模型上下文协议 |
| OTLP | OpenTelemetry Protocol，可观测性数据传输协议 |
| SSE | Server-Sent Events，服务端推送事件 |
| AI 网关 | 统一模型路由、MCP 接入、策略执行的网关服务 |
| AgentFactory | 本项目新增的智能体工厂，将 AppConfig 映射为 DeepAgent 实例 |
| AppManager | 本项目新增的应用管理器，管理应用配置和生命周期 |
| SessionManager | 本项目新增的会话管理器，管理会话和消息 |