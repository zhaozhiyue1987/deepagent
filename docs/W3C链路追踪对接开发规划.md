# W3C 链路追踪对接开发规划

> **适用项目**：DeepAgent 智能体编排平台  
> **对接方**：AI 网关（Higress）  
> **文档版本**：v1.0  
> **最后更新**：2026-08-05  
> **参考文档**：[对接联调方案.md](../对接联调方案.md)

---

## 1. 背景与目标

### 1.1 背景

AI 网关已支持 W3C Trace Context 透传：

```
上层 Agent Span
 └─ higress.gateway.request
    ├─ higress.ai.route
    └─ provider.request / higress.mcp.*
```

网关行为：
- 上层应用携带合法 `traceparent` 调用 Higress 时，网关保留原始 Trace ID，以传入 Span ID 为父级创建 `higress.gateway.request`。
- 向模型/MCP 上游继续透传新的 `traceparent`。
- 将网关、路由、MCP/模型上游请求的安全字段与 Span 写入 ClickHouse、Tempo。

**当前边界**：
- 上层应用仅支持 W3C 但不导出 OTLP：能关联同一 Trace ID，但 Tempo 只显示网关及其下游段。
- 第三方模型/MCP 上游不向 OTel Collector 导出 Trace：只展示网关侧的 `provider.request` / `higress.mcp.*` 时延与结果。
- 采集遵循脱敏白名单，不采集 Prompt、认证信息、工具参数和响应正文。

### 1.2 目标

1. **链路完整**：DeepAgent 导出 OTEL Span 到同一 Tempo 后端，使 `agent.run → gen_ai.chat → higress.gateway.request` 在同一 Trace ID 下自动拼接。
2. **配置可管理**：OTLP 端点、采样率、服务名等配置通过前端页面动态修改，无需重启服务。
3. **透传完整**：模型调用和 MCP 工具调用的出站 HTTP 请求携带 `traceparent` 和业务身份头。
4. **不重复计量**：Token 用量和成本由网关统一记录，DeepAgent 不重复统计，避免同一 Trace 成本翻倍。

---

## 2. 现状分析

### 2.1 已具备的能力

| 能力 | 实现位置 | 说明 |
|---|---|---|
| OTel Tracer 初始化 | `otel_config.py` `DeepAgentTracer` | 支持 OTLP gRPC 导出，默认 `localhost:4317` |
| `agent.run` span | `server.py` `/v1/chat/completions` | 携带 `agent.platform`、`agent.run_id` 等属性 |
| `gen_ai.chat` span | `server.py` | 包裹 agent.astream/ainvoke，但 Token 属性为 mock 值 |
| `mcp.tools.list` span | `server.py` `/mcp` 端点 | 仅在 HTTP 端点中创建 |
| `mcp.tools.call` span | `server.py` `/mcp` 端点 | 仅在 HTTP 端点中创建 |
| traceparent 提取 | `otel_config.py` `extract_context` | 从入站 HTTP 请求头提取 W3C Trace Context |
| traceparent 注入响应 | `otel_config.py` `inject_context` | 响应头回写 `traceparent` |
| 配置管理器 | `config_manager.py` `ConfigManager` | 持久化 OTel/模型配置到 `data/config.json` |

### 2.2 关键差距

| # | 差距 | 影响 | 优先级 |
|---|---|---|---|
| G1 | 模型调用未透传 traceparent 到网关 | ChatModel 的 httpx 请求不携带 `traceparent`，网关 `higress.gateway.request` 无法以 DeepAgent span 为父级，Tempo 链路断裂 | **P0** |
| G2 | MCP 工具调用未透传 traceparent 到网关 | `mcp_manager.call_tool/fetch_tools` 的 httpx 请求不携带 `traceparent`，网关 `higress.mcp.*` span 断链 | **P0** |
| G3 | Agent 内 MCP 工具调用无 span | Agent 通过 StructuredTool 调用 MCP 工具时不创建 `mcp.tools.call` span | **P0** |
| G4 | OTel 配置不可前端管理 | OTLP 端点、采样率等通过环境变量硬编码，修改需重启服务 | **P0** |
| G5 | 业务身份头未透传到网关 | `X-Agent-Run-Id` 等不随出站请求传递，网关无法关联 Agent Run | **P1** |
| G6 | Token/Cost 在 DeepAgent 和网关中重复记录 | `gen_ai.chat` span 写入 mock `token.input/output`、`cost.amount`，与网关 `higress.ai.route` 重复，聚合时成本翻倍 | **P1** |
| G7 | 缺少 `agent.plan` span | 方案中 `agent.run → agent.plan → gen_ai.chat` 层级缺失 | **P2** |

---

## 3. 目标架构

### 3.1 调用链层级

```text
agent.run (DeepAgent 入口创建)
├─ agent.plan (Agent 规划阶段)
│  └─ gen_ai.chat (模型调用)
│     └─ [traceparent 透传] → higress.gateway.request (网关侧)
│        └─ higress.ai.route → provider.request
└─ mcp.tools.call (工具调用)
   └─ [traceparent 透传] → higress.mcp.* (网关侧)
      └─ higress.mcp.adapter → upstream.http
```

### 3.2 系统架构

```text
┌─────────────────────────────────────────────────────────────┐
│                    前端 (React)                              │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐          │
│  │ 仪表盘  │ │ 应用管理 │ │ MCP服务 │ │ 技能管理 │          │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘          │
│  ┌─────────────────────────────────────────┐               │
│  │         系统设置 (Settings)              │               │
│  │  - OTel 配置 (OTLP端点/采样率/协议)      │               │
│  │  - 模型配置 (Base URL/API Key)           │               │
│  └─────────────────────────────────────────┘               │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP API
┌──────────────────────▼──────────────────────────────────────┐
│                   DeepAgent 后端 (FastAPI)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ ConfigManager │  │ AgentFactory │  │ MCPManager   │     │
│  │ (config.json) │  │ (httpx+trace)│  │ (httpx+trace)│     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         │                 │                 │              │
│         │     ┌───────────▼──────────┐      │              │
│         │     │  DeepAgentTracer     │      │              │
│         │     │  (OTLP gRPC/HTTP)    │      │              │
│         │     └───────────┬──────────┘      │              │
│         │                 │                 │              │
│         │  traceparent    │  traceparent    │              │
│         │  X-Agent-*      │  X-Agent-*      │              │
└─────────┼─────────────────┼─────────────────┼──────────────┘
          │                 │                 │
          ▼                 ▼                 ▼
   ┌──────────────────────────────────────────────┐
   │            AI 网关 (Higress)                  │
   │  higress.gateway.request                     │
   │  ├─ higress.ai.route → provider.request      │
   │  └─ higress.mcp.* → upstream.http            │
   └──────────────────────┬───────────────────────┘
                          │ OTLP export
                   ┌──────▼──────┐
                   │   Tempo     │
                   │  (Grafana)  │
                   └─────────────┘
```

---

## 4. 需求详述

### 4.1 [P0] OTel 配置前端可管理（G4）

#### 4.1.1 功能描述

将 OTel 链路追踪配置从环境变量硬编码改为前端可配置，支持运行时热更新，配置持久化到 `data/config.json`。

#### 4.1.2 配置项

| 配置项 | 字段名 | 类型 | 默认值 | 说明 |
|---|---|---|---|---|
| OTLP gRPC 端点 | `otlp_grpc_endpoint` | string | `127.0.0.1:4317` | OTLP gRPC 导出端点 |
| OTLP HTTP 端点 | `otlp_http_endpoint` | string | `http://127.0.0.1:4318/v1/traces` | OTLP/HTTP 导出端点 |
| 服务名称 | `service_name` | string | `deepagent` | Trace 中的 `service.name` |
| 采样率 | `sampling_rate` | float | `1.0` | 0.0~1.0，控制 Trace 采样比例 |
| 导出协议 | `export_protocol` | enum | `grpc` | `grpc` 或 `http` |
| 启用追踪 | `enabled` | boolean | `true` | 是否启用 OTel 链路追踪 |

#### 4.1.3 后端 API

```http
GET /v1/config/otel
```
**响应**：
```json
{
  "otlp_grpc_endpoint": "127.0.0.1:4317",
  "otlp_http_endpoint": "http://127.0.0.1:4318/v1/traces",
  "service_name": "deepagent",
  "sampling_rate": 1.0,
  "export_protocol": "grpc",
  "enabled": true
}
```

```http
PUT /v1/config/otel
Content-Type: application/json

{
  "otlp_grpc_endpoint": "10.0.0.5:4317",
  "export_protocol": "http",
  "otlp_http_endpoint": "http://10.0.0.5:4318/v1/traces",
  "sampling_rate": 0.5
}
```
**响应**：更新后的完整配置

**行为**：
- 更新后立即调用 `reinit_tracer()` 重建 Tracer Provider
- 旧 Provider 执行 `shutdown()` 刷新待发送 Span
- 配置持久化到 `data/config.json`

#### 4.1.4 前端页面

**页面路径**：`/settings`

**页面布局**：
```
┌─────────────────────────────────────────────────┐
│  系统设置                                        │
├─────────────────────────────────────────────────┤
│                                                 │
│  ┌─ 链路追踪 (OpenTelemetry) ────────────────┐  │
│  │                                           │  │
│  │  启用追踪        [✓] 开关                  │  │
│  │                                           │  │
│  │  导出协议        ○ gRPC  ● HTTP            │  │
│  │                                           │  │
│  │  OTLP gRPC 端点  [127.0.0.1:4317     ]    │  │
│  │  OTLP HTTP 端点  [http://127.0.0.1:4...]  │  │
│  │  服务名称        [deepagent           ]    │  │
│  │  采样率          [─────●──── 1.0  ]        │  │
│  │                                           │  │
│  │  当前状态：✅ 已连接 (gRPC → 127.0.0.1)   │  │
│  │                                           │  │
│  │              [测试连接]  [保存]            │  │
│  └───────────────────────────────────────────┘  │
│                                                 │
│  ┌─ 模型接入 ───────────────────────────────┐   │
│  │  Base URL   [http://127.0.0.1:8080/...]  │   │
│  │  API Key    [***************            ] │   │
│  │  默认模型   [max01                      ] │   │
│  │                          [保存]           │   │
│  └──────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
```

**交互细节**：
- 切换"导出协议"时，对应端点输入框高亮/启用，另一个灰显
- "测试连接"按钮：后端尝试向 OTLP 端点发送一个测试 Span，返回连通性结果
- "保存"按钮：调用 `PUT /v1/config/otel`，成功后显示"配置已生效"
- 页面加载时调用 `GET /v1/config/otel` 回填表单

#### 4.1.5 持久化

- 配置文件：`data/config.json`
- 首次启动：从环境变量生成默认配置文件
- 后续启动：从配置文件加载（环境变量仅作为回退）

```json
{
  "otel": {
    "otlp_grpc_endpoint": "127.0.0.1:4317",
    "otlp_http_endpoint": "http://127.0.0.1:4318/v1/traces",
    "service_name": "deepagent",
    "sampling_rate": 1.0,
    "export_protocol": "grpc",
    "enabled": true
  },
  "model": {
    "base_url": "http://127.0.0.1:8080/max01/v1",
    "api_key": "",
    "default_model": "max01"
  }
}
```

---

### 4.2 [P0] 模型调用 traceparent 透传（G1）

#### 4.2.1 功能描述

ChatModel 向 AI 网关发起 HTTP 请求时，自动注入当前活跃的 `traceparent`，使网关的 `higress.gateway.request` span 以 DeepAgent 的 `gen_ai.chat` span 为父级。

#### 4.2.2 实现方案

为 ChatModel 使用的 httpx 客户端添加 request event hook：

```python
def _inject_trace_headers(request: httpx.Request):
    """httpx event hook: 注入 W3C trace context 到出站请求。"""
    from deepagents.otel_config import get_tracer
    tracer = get_tracer()
    tracer.inject_context(request.headers)
```

在 `agent_factory.py` 中创建带 hook 的 httpx 客户端：

```python
_model_http_client = httpx.Client(
    proxy=None,
    event_hooks={"request": [_inject_trace_headers]},
)
_model_async_http_client = httpx.AsyncClient(
    proxy=None,
    event_hooks={"request": [_inject_trace_headers]},
)
```

**关键点**：
- httpx event hook 在当前 OTel context 中执行，`gen_ai.chat` span 是 current span 时，`inject_context` 自动写入正确的 `traceparent`
- 共享 httpx 客户端，所有模型请求复用同一连接池

#### 4.2.3 验收条件

- 模型调用时，网关收到的 HTTP 请求头包含 `traceparent: 00-<trace_id>-<span_id>-01`
- Tempo 中 `gen_ai.chat` span 与 `higress.gateway.request` span 父子关系正确

---

### 4.3 [P0] MCP 工具调用 traceparent 透传（G2）

#### 4.3.1 功能描述

`mcp_manager.fetch_tools()` 和 `mcp_manager.call_tool()` 向 MCP 网关发起请求时携带 `traceparent`。

#### 4.3.2 实现方案

在 `mcp_manager.py` 的 httpx 请求中注入 trace context：

```python
async def call_tool(self, server_id, tool_name, arguments):
    ...
    headers = {"Content-Type": "application/json", ...}
    headers.update(server.headers)

    # 注入 W3C trace context
    from deepagents.otel_config import get_tracer
    tracer = get_tracer()
    tracer.inject_context(headers)
    ...
```

同样在 `fetch_tools` 和 `_negotiate_session` 中注入。

#### 4.3.3 验收条件

- MCP 工具调用时，网关收到的请求头包含 `traceparent`
- Tempo 中 `mcp.tools.call` span 与网关 `higress.mcp.*` span 父子关系正确

---

### 4.4 [P0] Agent 内 MCP 工具调用补建 span（G3）

#### 4.4.1 功能描述

Agent 通过 StructuredTool 调用 MCP 工具时创建 `mcp.tools.call` span，使 Tempo 中能看到完整工具调用链。

#### 4.4.2 实现方案

在 `agent_factory.py` 的 `_build_mcp_tools` 中包裹 span 创建逻辑：

```python
def _make_caller(sid: str, tname: str) -> Any:
    async def _call(**kwargs: Any) -> Any:
        from deepagents.otel_config import get_tracer
        tracer = get_tracer()
        with tracer.mcp_tools_call_span(
            service_id=sid,
            tool_name=tname,
            tool_call_id=str(uuid.uuid4()),
        ):
            return await self.mcp_manager.call_tool(sid, tname, kwargs)
    return _call
```

#### 4.4.3 验收条件

- Agent 调用 MCP 工具时，Tempo 中出现 `mcp.tools.call` span
- `mcp.tools.call` 是 `agent.run` 的子 span
- `mcp.tools.call` 内部的 httpx 调用透传了 traceparent 到网关

---

### 4.5 [P1] 业务身份头透传（G5）

#### 4.5.1 功能描述

模型调用和 MCP 调用的出站 HTTP 请求携带 `X-Agent-Run-Id`、`X-Agent-Platform`、`X-Agent-Application-Id`。

#### 4.5.2 实现方案

使用 Python `contextvars` 在请求入口设置业务身份，httpx event hook 中读取并注入：

```python
# otel_config.py
import contextvars

_agent_run_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("agent_run_id", default="")
_agent_platform_var: contextvars.ContextVar[str] = contextvars.ContextVar("agent_platform", default="")
_agent_app_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("agent_app_id", default="")

def set_business_context(run_id: str, platform: str, app_id: str):
    _agent_run_id_var.set(run_id)
    _agent_platform_var.set(platform)
    _agent_app_id_var.set(app_id)

def get_business_headers() -> dict[str, str]:
    headers = {}
    if _agent_run_id_var.get():
        headers["X-Agent-Run-Id"] = _agent_run_id_var.get()
    if _agent_platform_var.get():
        headers["X-Agent-Platform"] = _agent_platform_var.get()
    if _agent_app_id_var.get():
        headers["X-Agent-Application-Id"] = _agent_app_id_var.get()
    return headers
```

在 `server.py` 入口设置 contextvar，在 httpx event hook 中读取。

#### 4.5.3 验收条件

- 出站请求携带 `X-Agent-Run-Id` 等业务身份头
- 网关审计日志中可按 `agent_run_id` 关联完整调用链

---

### 4.6 [P1] Token/成本统计职责划分（G6 修订）

#### 4.6.1 背景

AI 网关（Higress）直接面对模型供应商，已在 `higress.ai.route` / `provider.request` span 中记录 `token.input`、`token.output`、`cost.amount`，并写入 ClickHouse 作为计费权威数据源。

**问题**：如果 DeepAgent 在 `gen_ai.chat` span 中也写入同名属性，按 Trace ID 聚合总成本时会**翻倍**，导致成本统计错误。

#### 4.6.2 结论：DeepAgent 不重复记录 Token/成本

| 指标 | 记录方 | Span | 说明 |
|---|---|---|---|
| `token.input` | **网关** | `higress.ai.route` | 网关是计费权威，唯一数据源 |
| `token.output` | **网关** | `higress.ai.route` | 同上 |
| `cost.amount` | **网关** | `higress.ai.route` | 同上 |
| `gen_ai.request.model` | DeepAgent | `gen_ai.chat` | 记录请求的模型名，不涉及计量 |
| `gen_ai.response.model` | DeepAgent | `gen_ai.chat` | 记录实际路由到的模型（可选） |

#### 4.6.3 实现方案

**移除 `gen_ai.chat` span 中的 mock token/cost 属性**：

```python
# server.py - 当前代码（需移除）
chat_span.set_attribute("token.input", 100)    # ← 删除
chat_span.set_attribute("token.output", 50)    # ← 删除
chat_span.set_attribute("cost.amount", 0.001)  # ← 删除
```

**保留的 `gen_ai.chat` 属性**：
- `gen_ai.request.model`：模型名
- `higress.route_id`：网关路由 ID（若已知）
- `provider.name`：供应商名

#### 4.6.4 验收条件

- `gen_ai.chat` span 中**不含** `token.input`、`token.output`、`cost.amount` 属性
- 网关的 `higress.ai.route` span 中包含真实 Token/Cost 数据
- 按 Trace ID 聚合成本时不会翻倍

---

### 4.7 [P2] agent.plan span（G7）

#### 4.7.1 功能描述

在 `agent.run` 和 `gen_ai.chat` 之间增加 `agent.plan` span，表示 Agent 规划阶段。

#### 4.7.2 实现方案

在 `otel_config.py` 新增 `agent_plan_span` context manager，在 `server.py` 中包裹 `gen_ai.chat` span。

#### 4.7.3 验收条件

- Tempo 中 Span 层级为 `agent.run → agent.plan → gen_ai.chat`

---

## 5. Span 属性规范

### 5.1 最小 Span 属性

| Span 名称 | 必填属性 | 说明 |
|---|---|---|
| `agent.run` | `agent.platform`、`agent.application_id`、`agent.id`、`agent.run_id`、`tenant.id` | 一次智能体任务的根业务 Span |
| `agent.plan` | `agent.plan.step` | Agent 规划阶段 |
| `gen_ai.chat` | `gen_ai.request.model`、`higress.route_id`、`provider.name` | 一次模型推理（Token/Cost 由网关侧 `higress.ai.route` 记录，DeepAgent 不重复） |
| `mcp.tools.list` | `mcp.service_id`、`mcp.protocol`、`mcp.catalog_version` | 工具目录发现 |
| `mcp.tools.call` | `mcp.service_id`、`mcp.tool_name`、`tool_call_id`、`policy.decision` | 一次工具调用 |

### 5.2 安全约束

**禁止写入 Trace / 日志 / Metric labels 的内容**：
- API Key、Authorization、Cookie
- Prompt 原文、完整模型响应
- 完整工具参数
- 手机号/身份证等个人数据

工具参数只记录字段名、长度、摘要 hash 或明确脱敏后的值。

---

## 6. 实施计划

### 6.1 开发任务

| 序号 | 任务 | 改动文件 | 优先级 |
|---:|---|---|---|
| T1 | 创建 ConfigManager，持久化 OTel/模型配置 | `config_manager.py` (新建) | P0 |
| T2 | 扩展 DeepAgentTracer，支持 gRPC/HTTP 双协议、采样率、禁用 | `otel_config.py` | P0 |
| T3 | 新增 `reinit_tracer()` 支持热更新 | `otel_config.py` | P0 |
| T4 | server.py 引入 ConfigManager，从配置文件初始化 | `server.py` | P0 |
| T5 | 新增 `GET/PUT /v1/config/otel` API | `server.py` | P0 |
| T6 | 新增 `GET/PUT /v1/config/model` API | `server.py` | P0 |
| T7 | 前端新建 Settings 页面 | `frontend-react/src/pages/Settings/index.tsx` (新建) | P0 |
| T8 | 前端新增配置 API 调用 | `frontend-react/src/api/config.ts` (新建) | P0 |
| T9 | Layout 菜单和路由添加 Settings 入口 | `Layout.tsx`、`App.tsx` | P0 |
| T10 | 模型调用 httpx 注入 traceparent | `agent_factory.py` | P0 |
| T11 | MCP 工具调用 httpx 注入 traceparent | `mcp_manager.py` | P0 |
| T12 | Agent 内 MCP 工具调用补建 span | `agent_factory.py` | P0 |
| T13 | 业务身份头 contextvar 透传 | `otel_config.py`、`server.py`、`agent_factory.py` | P1 |
| T14 | 移除 gen_ai.chat 中的 mock token/cost，避免与网关重复统计 | `server.py` | P1 |
| T15 | `agent.plan` span | `otel_config.py`、`server.py` | P2 |

### 6.2 实施顺序

```text
阶段一：配置基础设施 (T1-T3)
  │
  ▼
阶段二：后端 API (T4-T6)
  │
  ├──────────┐
  ▼          ▼
阶段三a：    阶段三b：
前端页面     Trace透传
(T7-T9)     (T10-T12)
  │          │
  └────┬─────┘
       ▼
阶段四：增强功能 (T13-T15)
       │
       ▼
阶段五：E2E 验证
```

### 6.3 依赖关系

- T2 依赖 T1（需要 ConfigManager 提供配置）
- T3 依赖 T2（需要新的 Tracer 构造函数）
- T4 依赖 T1、T3（需要 ConfigManager 和 reinit_tracer）
- T5、T6 依赖 T4（需要 server.py 集成 ConfigManager）
- T7、T8 依赖 T5、T6（需要后端 API 就绪）
- T10 依赖 T2（需要 Tracer 的 inject_context）
- T11 依赖 T2
- T12 依赖 T2
- T13 依赖 T10、T11（需要 httpx hook 就绪）

---

## 7. 验收标准

### 7.1 功能验收

| # | 验收项 | 验证方法 |
|---|---|---|
| V1 | 前端 Settings 页面可读取和保存 OTel 配置 | 页面操作，检查 `data/config.json` 更新 |
| V2 | 配置保存后 Tracer 热更新，无需重启 | 修改采样率后发起新对话，Span 按新配置导出 |
| V3 | 模型调用 traceparent 透传到网关 | 抓包/网关日志确认请求头包含 `traceparent` |
| V4 | MCP 工具调用 traceparent 透传 | 同上 |
| V5 | Tempo 中完整链路拼接 | `agent.run → gen_ai.chat → higress.gateway.request` 在同一 Trace ID |
| V6 | MCP 工具调用 span 完整 | `agent.run → mcp.tools.call → higress.mcp.*` 在同一 Trace ID |
| V7 | Token/Cost 不重复统计 | `gen_ai.chat` span 不含 `token.input/output`、`cost.amount`；网关 span 中包含真实值 |
| V8 | 业务身份头透传 | 网关审计日志中可按 `agent_run_id` 关联 |
| V9 | Span 属性不含敏感数据 | 检查 Tempo 中 Span 属性，无 Prompt/API Key 等 |

### 7.2 边界条件

| 场景 | 预期行为 |
|---|---|
| OTel 禁用 (`enabled=false`) | 不创建任何 Span，不影响正常对话 |
| OTLP 端点不可达 | 对话正常进行，Span 导出失败不影响业务 |
| 采样率=0 | 不导出 Span |
| 前端配置非法值 | 后端校验返回 400，不更新配置 |
| 服务重启 | 从 `data/config.json` 恢复配置 |

---

## 8. 文件清单

### 8.1 新增文件

| 文件路径 | 说明 |
|---|---|
| `deepagents/libs/deepagents/deepagents/config_manager.py` | 系统配置管理器 |
| `frontend-react/src/pages/Settings/index.tsx` | 系统设置前端页面 |
| `frontend-react/src/api/config.ts` | 配置 API 调用 |
| `frontend-react/src/types/config.ts` | 配置类型定义 |
| `docs/W3C链路追踪对接开发规划.md` | 本文档 |

### 8.2 修改文件

| 文件路径 | 改动内容 |
|---|---|
| `deepagents/libs/deepagents/deepagents/otel_config.py` | 支持双协议导出、采样率、热更新 |
| `deepagents/libs/deepagents/deepagents/server.py` | 引入 ConfigManager，新增配置 API |
| `deepagents/libs/deepagents/deepagents/main.py` | 从 ConfigManager 初始化 |
| `deepagents/libs/deepagents/deepagents/agent_factory.py` | httpx trace 注入、MCP span 补建 |
| `deepagents/libs/deepagents/deepagents/mcp_manager.py` | httpx trace 注入 |
| `frontend-react/src/components/Layout.tsx` | 菜单添加 Settings 入口 |
| `frontend-react/src/App.tsx` | 路由添加 /settings |

---

## 9. 错误处理

| 错误类型 | 处理方式 |
|---|---|
| 配置文件读取失败 | 回退到环境变量默认值，记录警告日志 |
| OTLP 导出失败 | 记录错误日志，不影响业务逻辑 |
| 配置值非法 | 返回 400 错误，提示具体字段和原因 |
| Tracer 重建失败 | 保留旧配置，返回 500 错误，提示重试 |

---

## 10. 后续扩展

- **P2 阶段**：策略中心、工具 ACL、缓存、成本/工具联合分析
- **P3 阶段**：A2A Agent Card、Task 生命周期、流式任务、异步回调与跨平台智能体协作
- **可观测性增强**：Metrics（调用次数、延迟分位数）、Logs 关联（Loki）
- **告警**：基于 Trace 的异常检测（错误率突增、延迟突增）
