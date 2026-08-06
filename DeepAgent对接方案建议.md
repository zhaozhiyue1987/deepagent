# DeepAgent 侧对接方案建议与注意事项

**适用范围**：DeepAgent 与 AI 网关（Higress）的对接联调，基于 [对接联调方案.md](file:///Users/zhao/项目开发/deepagents/对接联调方案.md) 与当前实际实现状态梳理。
**角色定位**：DeepAgent 在联调方案中是“智能体应用和编排平台”，对端是 AI 网关。

---

## 1. 当前实现状态总览

### 1.1 已满足的对接要求

| 对接要求 | 实现位置 | 状态 |
|---|---|---|
| W3C `traceparent` 透传到网关 | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py) `TraceInjectingAsyncClient` / `TraceInjectingSyncClient` | ✅ |
| 业务身份头透传（`X-Agent-Run-Id` / `X-Agent-Platform` / `X-Agent-Application-Id`） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L80-L88) `get_business_headers` + `set_business_context` | ✅ |
| `agent.run` 根 Span（含 `agent.platform` / `agent.application_id` / `agent.id` / `agent.run_id` / `tenant.id`） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L228-L256) `agent_run_span` + [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L721) | ✅ |
| `gen_ai.chat` 子 Span（含 `gen_ai.request.model` / `provider.name` / `higress.route_id`） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L264-L285) + [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L809) | ✅ |
| `mcp.tools.list` Span（含 `mcp.service_id` / `mcp.protocol` / `mcp.catalog_version`） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L290-L318) + [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L1009) | ✅ |
| `mcp.tools.call` Span（含 `mcp.service_id` / `mcp.tool_name` / `tool_call_id` / `policy.decision`） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L322-L352) + [agent_factory.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/agent_factory.py#L209) + [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L1041) | ✅ |
| 敏感信息脱敏（Span 属性不含 `token.input` / `token.output` / `cost.amount` / Prompt / Authorization） | 全局策略，已 grep 验证无 `token.*` / `cost.*` 属性 | ✅ |
| OTLP 导出（gRPC/HTTP 双协议，前端可配） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L162-L186) + `ConfigManager` | ✅ |
| Tracer 热更新（运行时修改 OTel 配置无需重启） | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L432-L465) `reinit_tracer` | ✅ |
| OTLP 端点绕过系统代理 | [otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L42-L60) `_bypass_proxy_for_endpoint` | ✅ |
| SSE 流式对话（content / reasoning_content 分离） | [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L819) `generate_sse` | ✅ |
| MCP Streamable HTTP + Legacy SSE 双协议支持 | [mcp_manager.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/mcp_manager.py#L196) `_sse_mcp_exchange` | ✅ |

### 1.2 部分满足 / 未满足的对接要求

| 对接要求 | 当前状态 | 后续建议 |
|---|---|---|
| `agent.plan` Span | ❌ 未实现（[对接联调方案.md](file:///Users/zhao/项目开发/deepagents/对接联调方案.md) 4.4 节调用链中要求 `agent.run → agent.plan`） | 在 DeepAgent 规划阶段补埋点 |
| `tracestate` 原样透传 | ⚠️ 仅在 [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L704-L705) 提取并注入根上下文，出站请求未显式回写 `tracestate` | 通过 `TraceContextTextMapPropagator` 自动处理即可，无需手工写入 |
| `baggage` 处理 | ❌ 未实现 | 联调方案明确“默认丢弃或严格 allowlist”，可暂不处理 |
| `policy.decision` 属性值 | ⚠️ Span 已建，但属性值目前为空字符串 | 需从网关响应头解析策略决策并回填 |
| `gen_ai.chat` 的 `token.input` / `token.output` / `cost.amount` | ✅ 正确未记录（由网关统一统计） | 保持现状，避免双重计费 |

---

## 2. 对接方案建议

### 2.1 Trace 上下文传递链路

**入口侧（平台 → DeepAgent）**：DeepAgent 在 [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L704-L705) 从请求头提取 `traceparent` / `tracestate`，通过 `tracer.extract_context()` 还原 parent context，再以该 context 创建 `agent.run` 根 Span。

**出口侧（DeepAgent → 网关）**：所有出站 HTTP 请求（模型调用 + MCP 调用）必须经过 `TraceInjectingAsyncClient` / `TraceInjectingSyncClient`。这两个 client 重写了 `send()` 方法，在请求发出前调用 `inject_trace_and_business_headers()`，确保 `traceparent` 和 `X-Agent-*` 头被注入。

**调用链层级**（已验证）：
```
agent.run
├─ gen_ai.chat
│  └─ higress.gateway.request      ← 网关侧
│     └─ higress.ai.model          ← 网关侧
└─ mcp.tools.call
   └─ higress.gateway.request      ← 网关侧
```

### 2.2 模型接入建议

1. **统一走网关**：DeepAgent 的 `MODEL_BASE_URL` 必须指向 AI 网关的 OpenAI 兼容入口（例如 `http://127.0.0.1:18000/v1`），不直接连模型供应商。`MODEL_BASE_URL` 必须以 `/v1` 结尾，[server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py) 与 [agent_factory.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/agent_factory.py) 会自动补全后缀。
2. **禁用系统代理**：通过共享的 `httpx.Client(proxy=None)` / `httpx.AsyncClient(proxy=None)` 注入 `http_client` 与 `http_async_client`，避免本地网关请求被系统代理拦截。模块级声明并复用，禁止在请求路径内新建 client。
3. **Token 与成本统计由网关负责**：DeepAgent 不在 Span 中记录 `token.input` / `token.output` / `cost.amount`，避免同一 Trace 下 Token 被算两遍。若后续需要独立观测 Token 趋势（非计费用途），使用 `agent.token.input` / `agent.token.output` 避免与网关冲突。
4. **流式响应**：使用 `agent.astream_events(version="v2")` 获取 token 级流式输出，分离 `content` 与 `reasoning_content` 字段，支持思考模式模型。

### 2.3 MCP 工具接入建议

1. **协议双栈支持**：[mcp_manager.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/mcp_manager.py) 同时支持 Streamable HTTP（标准 MCP）和 Legacy SSE Transport。对 SSE 类 MCP，必须先通过 GET 建立 SSE 流，从 `event: endpoint` 事件中解析动态 POST URL，再发送 JSON-RPC 请求。
2. **配置由平台下发**：MCP 服务配置（`type` / `base_url` / `headers` / `timeout`）通过 `MCPServerManager` 持久化在 `data/mcp_servers.json`，不手工把上游密钥写入 `.mcp.json`。
3. **错误降级策略**（遵循联调方案 4.5 节）：
   - `MCP_PROTOCOL_UNSUPPORTED`：不重试，标记服务不可用
   - `MCP_AUTH_DENIED`：不重试，提示刷新凭证
   - `MCP_POLICY_DENIED`：不绕过，选择其他工具或请求人工审批
   - `MCP_RATE_LIMITED`：按 `retry_after_ms` 有界重试（最多 3 次）
   - `MCP_UPSTREAM_TIMEOUT`：根据工具幂等性决定是否重试一次
4. **MCP 调用必须创建 `mcp.tools.call` Span**：在 [agent_factory.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/agent_factory.py#L209) 和 [server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L1041) 中已埋点。

### 2.4 OTel 配置前端化管理

1. **配置持久化**：通过 `ConfigManager` 从 `data/config.json` 加载 OTel 配置（OTLP endpoint、protocol、sampling_rate、service_name、enabled），支持环境变量回退。
2. **热更新**：通过 `reinit_tracer()` 在运行时修改 OTel 配置，无需重启服务。该函数会先 shutdown 旧 provider 刷盘 pending spans，再重置 `_TRACER_PROVIDER_SET_ONCE` 标志创建新 provider。
3. **前端 API**：通过 `/v1/config` 接口暴露 GET / PUT，前端 Settings 页面可直接编辑。

---

## 3. 注意事项（已踩过的坑）

### 3.1 Trace 上下文丢失（关键坑）

**现象**：`agent.run` Span 与网关 `higress.gateway.request` Span 出现在两个不同的 Trace ID 下，无法串联。

**根因**：httpx 的 `event_hooks` 在 LangGraph 深层 async 调用链（`astream_events` 内部 task 调度）中会丢失 OTel context，导致注入的 `traceparent` 中的 `trace_id` 与当前 active span 不一致。

**修复**：弃用 `event_hooks` 方案，改用 `TraceInjectingAsyncClient` / `TraceInjectingSyncClient` 重写 `send()` 方法。`send()` 是所有 HTTP 请求的唯一入口，能保证 OTel context 正确注入。

**验证**：在 Tempo 中确认同一 Trace ID 下存在完整链路 `agent.run → gen_ai.chat → higress.gateway.request → higress.ai.model`。

### 3.2 OpenAI SDK 内置 OTel 集成干扰

**风险**：OpenAI Python SDK 2.53.0 内置 OpenTelemetry 集成，可能覆盖自定义 `traceparent` 头，导致 Trace ID 不匹配。

**建议**：监控 OpenAI SDK 版本升级；若发现 Trace ID 再次不一致，优先排查此问题，必要时设置 `OPENAI_TELEMETRY=false`。

### 3.3 LangChain 非标准字段剥离

**现象**：本地模型（max01 / kimi-k2.6）在思考模式下返回 `reasoning_content` 字段，但 LangChain 的 `ChatOpenAI` 会剥离非标准字段，导致多轮工具调用时 400 错误。

**修复**：[agent_factory.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/agent_factory.py#L31-L50) 中自定义 `ChatModel`（继承 `ChatDeepSeek`），重写 `_get_request_payload()` 在 assistant 消息中回写 `reasoning_content`。

### 3.4 OTLP 导出被系统代理拦截

**现象**：Span 无法到达本地 OTel Collector，Tempo 中看不到 DeepAgent 侧 Span。

**根因**：grpcio 和 requests 都遵循 `HTTP_PROXY` / `HTTPS_PROXY` 环境变量，当 Collector 运行在 localhost 时，导出请求会被系统代理拦截并丢弃。

**修复**：[otel_config.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/otel_config.py#L42-L60) `_bypass_proxy_for_endpoint()` 在初始化 tracer 时自动将 OTLP endpoint 的 host 加入 `NO_PROXY` / `no_proxy` 环境变量。

### 3.5 LangChain ChatDeepSeek 绕过 event_hooks

**风险**：`ChatDeepSeek`（继承自 `ChatOpenAI`）在创建 OpenAI 客户端时可能绕过自定义 httpx event_hooks，导致 traceparent 注入失败。

**修复**：使用 `TraceInjectingAsyncClient` wrapper 类（重写 `send()`）替代 event_hooks，并将该 client 通过 `http_async_client` 参数注入 `ChatModel`。

### 3.6 SSE MCP 工具调用 400 错误

**现象**：SSE 类 MCP 同步工具显示 "Request failed with status code 400"。

**根因**：Legacy SSE Transport 协议要求先用 GET 建立 SSE 流，从 `event: endpoint` 事件中接收动态 POST URL，再发送 JSON-RPC 请求。原代码直接 POST initialize，违反协议。

**修复**：[mcp_manager.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/mcp_manager.py#L196) 新增 `_sse_mcp_exchange()` 方法，处理 SSE 流读取、动态 endpoint 解析和顺序 POST 请求（initialize → notifications/initialized → tools/list/call）。

### 3.7 数据路径依赖 cwd 导致多套数据

**现象**：从不同目录启动后端，加载的应用配置不一致。

**根因**：原代码使用相对路径 `data/...`，依赖启动时的 cwd。

**修复**：[server.py](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L40-L43) 基于 `__file__` 计算 `_BASE_DIR` 和 `DATA_DIR`，所有数据路径改为绝对路径。可通过 `DEEPAGENT_DATA_DIR` 环境变量覆盖。

### 3.8 Pydantic 模型序列化

**约束**：所有 Pydantic 模型序列化必须使用 `model_dump(mode="json")`，否则 datetime 对象会引发序列化错误。

### 3.9 SQLite 事务提交

**约束**：SQLite session 事务必须在读取更新数据前显式 `commit()`，否则读不到最新数据。

### 3.10 FastAPI 异常处理顺序

**约束**：FastAPI endpoint 必须在通用 `Exception` 处理前显式 `re-raise HTTPException`，否则 404/400 等业务异常会被吞掉并返回 500。

### 3.11 流式响应中 OTel Span 上下文提前退出（关键坑）

**现象**：命令行调用（`stream:false`）链路完整，前端调用（`stream:true`）只有模型路由记录，MCP 调用完全不可见，网关 access log 中模型调用和 MCP 调用的 trace_id 从不匹配。

**根因**：FastAPI 的 `StreamingResponse` 在 `return` 时立即结束 endpoint 函数，外层 `with tracer.agent_run_span(...)` 和 `with tracer.gen_ai_chat_span(...)` 块随之退出，span 被 `.end()` 关闭。但异步生成器 `generate_sse()` 是在 `return` 之后才被 FastAPI 消费执行的——此时 OTel context 已不活跃，`trace.get_current_span()` 返回 None，导致：
- 模型调用（`agent.astream_events` 内部）的 traceparent 注入到错误 context
- MCP 工具调用（`_make_caller` 内部）的 `mcp_tools_call_span` 创建在孤立 context 中

```python
# 错误结构
with tracer.agent_run_span(...):          # span A
    with tracer.gen_ai_chat_span(...):    # span B
        if request.stream:
            async def generate_sse():     # 仅定义，未执行
                ...
            return StreamingResponse(generate_sse(), ...)
            # ↑ return 后 A、B 立即关闭，span 被 end()
        else:
            await agent.ainvoke(...)      # 命令行路径：span 内执行 ✓
```

**修复**：在 `return` 前通过 `opentelemetry.context.get_current()` 捕获带 active span 的 context，在生成器内部 `attach` 该 context，确保整个流式响应消费期间 span 保持活跃：

```python
with tracer.gen_ai_chat_span(...) as chat_span:
    if request.stream:
        from opentelemetry.context import get_current, attach, detach
        captured_otel_context = get_current()

        async def generate_sse():
            token = attach(captured_otel_context)
            try:
                async for event in agent.astream_events(...):
                    # MCP 工具调用在此发生，span 已 active
                    # trace.get_current_span() 返回有效 span ✓
                    ...
            finally:
                detach(token)

        return StreamingResponse(generate_sse(), ...)
```

**验证**：流式和非流式两种模式下，模型调用和 MCP 调用的 trace_id 必须一致，`inject_trace_headers` 日志中 `span=mcp.tools.call trace_id=...` 必须出现而非 `NO active span`。

**参考**：[server.py generate_sse](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L831-L930)。

### 3.12 LangGraph 异步任务调度中 OTel contextvars 丢失

**现象**：`mcp_tools_call_span` 的 `start_as_current_span` 在同步代码块设置 span，但 LangGraph 的 `StructuredTool` 通过 coroutine 异步执行，内部任务调度创建新 asyncio task 时 OTel contextvars 丢失，导致 `call_tool()` 内部 `trace.get_current_span()` 返回 None。

**根因**：`asyncio.create_task` 不会自动复制 OTel contextvars 到新 task。

**修复**：在 [agent_factory.py `_make_caller`](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/agent_factory.py#L203-L227) 中显式 `attach(set_span_in_context(span))`，确保整个异步调用链中 span 可见：

```python
with tracer.mcp_tools_call_span(...) as span:
    token = attach(set_span_in_context(span))
    try:
        return await self.mcp_manager.call_tool(sid, tname, kwargs)
    finally:
        detach(token)
```

### 3.13 诊断日志配置缺失

**现象**：`inject_trace_headers` 的 `logger.info()` 日志不输出，导致误判 MCP 未被调用。

**根因**：Python 应用 logger（`deepagents.*`、`deepagent.trace`）默认 WARNING 级别，`info` 日志不输出；且 `mcp_manager.py` 和 `server.py` 使用 `logger.info()` 但未导入/定义 `logger`，引发 `NameError` 被 agent 捕获，形成"看不到 MCP 调用"的假象。

**修复**：
1. [server.py lifespan](file:///Users/zhao/项目开发/deepagents/deepagents/libs/deepagents/deepagents/server.py#L89-L94) 添加 `logging.basicConfig(level=INFO)` 和 `getLogger("deepagents").setLevel(INFO)`
2. `mcp_manager.py` 和 `server.py` 添加 `import logging` + `logger = logging.getLogger(__name__)`

**教训**：诊断日志是排查链路问题的关键证据，必须确保日志级别和 logger 定义正确，否则会误导排查方向。

---

## 4. 后续改进项

| 优先级 | 改进项 | 说明 |
|---|---|---|
| P1 | 流式响应 OTel context 持久化验证 | 已通过 `attach`/`detach` 修复（见 3.11），需在压测中验证长流式场景的稳定性 |
| P1 | 诊断日志规范 | 已开启 `deepagents.*` logger INFO 级别（见 3.13），后续应规范化日志级别与命名 |
| P1 | 补充 `agent.plan` Span | 在 DeepAgent 规划阶段创建 `agent.plan` 子 Span，完善联调方案 4.4 节调用链 |
| P2 | 回填 `policy.decision` 属性 | 从网关响应头解析策略决策结果，写入 `mcp.tools.call` Span 的 `policy.decision` 属性 |
| P2 | 处理 `tracestate` 透传 | 虽然 propagator 会自动处理，但建议显式校验出站请求是否携带 `tracestate` |
| P3 | `baggage` 支持 | 联调方案明确“默认丢弃或严格 allowlist”，可暂不处理 |
| P3 | `higress.mcp.policy` Span 关联 | 网关侧 Span，DeepAgent 侧无需创建，但需验证 Trace 串联 |

---

## 5. 验证方式

### 5.1 端到端验证

1. **发起请求**：向前端发送一条带 `app_id` 的对话请求。
2. **查看 Tempo**：在 Tempo 中搜索 `agent.run` Span，记录其 Trace ID。
3. **验证链路完整性**：同一 Trace ID 下应存在：
   - `agent.run`（DeepAgent 根 Span）
   - `gen_ai.chat`（DeepAgent 模型调用 Span）
   - `higress.gateway.request`（网关 Span）
   - `higress.ai.model`（网关模型上游 Span）
   - 若触发 MCP 工具调用：`mcp.tools.call` → `higress.gateway.request` → `higress.mcp.call`
4. **验证 Trace ID 一致性**：DeepAgent 发出的 `traceparent` 头中的 `trace_id` 必须与 `agent.run` Span 的 `trace_id` 一致。

### 5.2 敏感信息校验

在 Tempo 中检查所有 DeepAgent 侧 Span 的属性，确认：
- 不含 `Authorization` / `api_key` / `token` 等认证字段
- 不含 `prompt` / `messages` / `content` 等请求内容
- 不含 `token.input` / `token.output` / `cost.amount`（由网关统计）

### 5.3 错误降级验证

模拟各类 MCP 错误（协议不兼容、鉴权失败、策略拒绝、限流、超时），验证 DeepAgent 是否按联调方案 4.5 节的策略处理。
