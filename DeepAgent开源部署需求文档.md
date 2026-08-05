# DeepAgent 开源部署需求文档

## 1. 项目背景

### 1.1 项目目标

基于开源 DeepAgent 智能体编排平台进行部署，与 AI 网关进行对接联调，实现智能体应用的完整闭环。

### 1.2 项目范围

| 范围 | 说明 |
|---|---|
| **本项目负责** | DeepAgent 开源平台部署、智能体编排配置、MCP Client 接入、Trace 埋点 |
| **本项目不负责** | AI 网关搭建（由其他项目负责）、智能体应用平台搭建（由其他项目负责） |
| **对接目标** | AI 网关（模型路由 + MCP 工具网关）、智能体应用平台（上游调用方） |

### 1.3 技术选型

| 组件 | 技术选型 | 说明 |
|---|---|---|
| 智能体编排平台 | DeepAgent (LangChain 开源) | 基于 LangGraph 的生产级 Agent Harness |
| 开发语言 | Python / TypeScript | DeepAgent 双语言支持 |
| 模型调用协议 | OpenAI-compatible HTTP API | `/v1/chat/completions` |
| 工具调用协议 | MCP Streamable HTTP | JSON-RPC 2.0 |
| 可观测性 | OpenTelemetry (OTLP) | W3C Trace Context |
| 部署方式 | Docker Compose / Kubernetes | 生产级部署 |

---

## 2. DeepAgent 开源项目概述

### 2.1 DeepAgent 核心能力

DeepAgent 是 LangChain 官方开源的生产级智能体编排框架（Agent Harness），提供以下核心能力：

| 能力 | 说明 |
|---|---|
| **Sub-agents** | 子智能体委派，支持将任务分解到隔离的上下文窗口中执行 |
| **Context Management** | 上下文管理，长工具输出自动卸载到磁盘 |
| **Persistent Memory** | 持久化记忆，支持短期和长期记忆 |
| **Human-in-the-Loop** | 人工审批环节，支持关键决策的人工介入 |
| **Filesystem** | 文件系统抽象，支持本地和沙箱化后端 |
| **Shell Access** | Shell 访问能力，支持命令执行 |
| **Skills** | 技能系统，支持专业知识和可复用脚本 |
| **Planning** | 任务规划，支持多步骤任务分解和执行 |

### 2.2 DeepAgent 部署架构

```text
DeepAgent Deploy
├── Agent Orchestration (LangGraph)
│   ├── Planner (任务规划)
│   ├── Sub-agents (子智能体)
│   ├── Memory (记忆管理)
│   └── Skills (技能系统)
├── Server Endpoints (30+ 端点)
│   ├── MCP (作为工具被调用)
│   ├── A2A (跨智能体协作)
│   ├── Agent Protocol (UI 交互)
│   ├── Human-in-the-loop (人工审批)
│   └── Memory endpoints (记忆访问)
├── Sandbox Integration
│   ├── Daytona / Runloop / Modal
│   └── LangSmith Sandboxes
└── Observability
    ├── OpenTelemetry
    └── LangSmith Tracing
```

### 2.3 DeepAgent 配置要素

| 配置项 | 说明 | 示例 |
|---|---|---|
| `model` | 使用的大语言模型 | `enterprise-chat` (经 AI 网关路由) |
| `AGENTS.md` | 智能体核心指令集 | 定义智能体角色、行为、约束 |
| `skills` | 智能体技能 | Markdown 文件 + 执行脚本 |
| `mcp.json` | MCP 工具配置 | 连接 AI 网关的 MCP 服务 |
| `sandbox` | 沙箱环境 | 代码执行、文件操作隔离环境 |

---

## 3. 部署需求

### 3.1 环境需求

#### 3.1.1 基础设施

| 资源 | 最低配置 | 推荐配置 | 说明 |
|---|---|---|---|
| CPU | 4 核 | 8 核 | 并发智能体执行 |
| 内存 | 8 GB | 16 GB | 多智能体 + 沙箱 |
| 存储 | 50 GB SSD | 100 GB SSD | 记忆存储 + 沙箱文件系统 |
| 网络 | 100 Mbps | 1 Gbps | 模型调用 + MCP 通信 |

#### 3.1.2 软件依赖

| 软件 | 版本要求 | 用途 |
|---|---|---|
| Python | >= 3.10 | DeepAgent 运行时 |
| Node.js | >= 18 | TypeScript 版本 / 前端 |
| Docker | >= 24.0 | 容器化部署 |
| Docker Compose | >= 2.20 | 编排部署 |
| Git | >= 2.30 | 代码版本管理 |

#### 3.1.3 外部服务依赖

| 服务 | 提供方 | 用途 | 接入方式 |
|---|---|---|---|
| AI 网关 | AI 网关团队 | 模型路由 + MCP 工具网关 | OpenAI-compatible API + MCP Streamable HTTP |
| LangSmith (可选) | LangChain | 可观测性 + 部署管理 | SaaS / 自托管 |
| 沙箱服务 (可选) | Daytona/Runloop/Modal | 代码执行隔离环境 | API |

### 3.2 部署模式

#### 3.2.1 开发环境部署

```yaml
# docker-compose.dev.yml
services:
  deepagent:
    image: deepagent/deepagent:latest
    ports:
      - "18800:18800"  # Agent API (避免使用常用端口 8000)
      - "18801:18801"  # MCP endpoint (8001 已被 Docker 占用)
    environment:
      - MODEL_BASE_URL=https://ai-gateway.example.com/v1
      - MODEL_API_KEY=${PLATFORM_TOKEN}
      - MCP_GATEWAY_URL=https://ai-gateway.example.com/mcp
      - OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
    volumes:
      - ./config:/app/config
      - ./skills:/app/skills
      - agent-data:/app/data

  # 可选：本地沙箱
  sandbox:
    image: deepagent/sandbox:latest
    ports:
      - "18802:18802"  # Sandbox (避免使用常用端口 8002)

volumes:
  agent-data:
```

#### 3.2.2 生产环境部署

| 部署项 | 配置要求 |
|---|---|
| 副本数 | >= 2 (高可用) |
| 健康检查 | `/health` 端点，30s 间隔 |
| 资源限制 | CPU: 4核/内存: 8Gi per pod |
| 持久化存储 | PVC for memory + sandbox data |
| 网络策略 | 仅允许访问 AI 网关 + OTLP Collector |
| 密钥管理 | K8s Secrets / Vault 管理 Token |

### 3.3 部署步骤

#### 3.3.1 基础部署流程

| 步骤 | 操作 | 说明 |
|---|---|---|
| 1 | 克隆 DeepAgent 仓库 | `git clone github.com/langchain-ai/deepagents` |
| 2 | 配置环境变量 | 模型 URL、API Key、MCP 网关地址 |
| 3 | 配置 AGENTS.md | 定义智能体指令集 |
| 4 | 配置 mcp.json | 配置 AI 网关 MCP 服务连接 |
| 5 | 配置 skills | 添加智能体技能 |
| 6 | 启动服务 | `deepagents deploy` 或 Docker Compose |
| 7 | 验证部署 | 健康检查 + 基础功能测试 |

#### 3.3.2 配置示例

**mcp.json (连接 AI 网关)**

```json
{
  "mcpServers": {
    "travel-tools": {
      "type": "http",
      "url": "https://ai-gateway.example.com/mcp/travel-tools",
      "headers": {
        "Authorization": "Bearer ${AGENT_RUNTIME_TOKEN}",
        "X-Agent-Run-Id": "${AGENT_RUN_ID}",
        "X-Agent-Platform": "deepagent",
        "X-Agent-Application-Id": "${APP_ID}"
      }
    }
  }
}
```

**模型调用配置**

```yaml
model:
  base_url: "https://ai-gateway.example.com/v1"
  api_key: "${PLATFORM_TOKEN}"
  model_name: "enterprise-chat"
  timeout: 60
  max_retries: 3
```

---

## 4. 对接需求

### 4.1 与 AI 网关对接

#### 4.1.1 模型调用对接

| 对接项 | 要求 |
|---|---|
| 接口协议 | OpenAI-compatible `/v1/chat/completions` |
| 认证方式 | Bearer Token (平台签发) |
| Trace 透传 | 必须透传 `traceparent`、`tracestate` |
| 业务头 | 透传 `X-Agent-Run-Id`、`X-Agent-Platform`、`X-Agent-Application-Id` |
| 流式支持 | 支持 `stream: true` SSE 响应 |
| 工具调用 | 支持 `tools` 参数传递 |

#### 4.1.2 MCP 工具调用对接

| 对接项 | 要求 |
|---|---|
| 传输协议 | MCP Streamable HTTP |
| 端点格式 | `https://ai-gateway.example.com/mcp/{service-id}` |
| 支持方法 | `initialize`、`notifications/initialized`、`tools/list`、`tools/call` |
| 协议版本 | JSON-RPC 2.0 |
| 认证 | Bearer Token + MCP 专用头 |
| 配置来源 | 由智能体平台下发，不手工配置上游密钥 |

#### 4.1.3 Trace 对接

| 对接项 | DeepAgent 职责 |
|---|---|
| 根 Trace | 接收智能体平台的 `traceparent`，不自行创建根 Trace |
| Span 创建 | 创建 `agent.run` 根 Span |
| 子 Span | 为模型调用创建 `gen_ai.chat` Span |
| MCP Span | 为 MCP 调用创建 `mcp.tools.call` Span |
| 属性填充 | 按规范填充必填属性 |
| OTLP 输出 | 将 Span 发送到 OTLP Collector |

### 4.2 与智能体应用平台对接

| 对接项 | 要求 |
|---|---|
| 调用入口 | 接收平台下发的智能体运行请求 |
| Trace 继承 | 接收平台生成的根 `traceparent` |
| 身份头 | 接收并透传 `X-Agent-Platform`、`X-Agent-Application-Id`、`X-Agent-Run-Id` |
| 结果返回 | 返回执行结果、Token 消耗、工具调用摘要 |
| 错误分类 | 按约定返回错误码，支持平台进行重试/降级决策 |

---

## 5. 开发需求

### 5.1 P1 阶段开发任务

#### 5.1.1 DeepAgent 埋点 (P1-04)

| 任务 | 说明 | 验收条件 |
|---|---|---|
| OTel Instrumentor 接入 | 集成 OpenTelemetry SDK | Span 正确输出到 OTLP Collector |
| `agent.run` Span | 创建根业务 Span | 包含 `agent.platform`、`agent.application_id`、`agent.id`、`agent.run_id`、`tenant.id` |
| `gen_ai.chat` Span | 模型调用 Span | 包含 `gen_ai.request.model`、`higress.route_id`、`provider.name`、`token.input`、`token.output`、`cost.amount` |
| `mcp.tools.list` Span | 工具目录发现 Span | 包含 `mcp.service_id`、`mcp.protocol`、`mcp.catalog_version` |
| `mcp.tools.call` Span | 工具调用 Span | 包含 `mcp.service_id`、`mcp.tool_name`、`tool_call_id`、`policy.decision` |
| Trace 继承 | 接收并继承上游 `traceparent` | 子 Span 正确关联到根 Trace |
| 敏感信息过滤 | 禁止写入敏感数据 | 日志/Trace 中无 API Key、Prompt、完整响应 |

#### 5.1.2 MCP Client 配置 (P1-01 配合)

| 任务 | 说明 | 验收条件 |
|---|---|---|
| 标准 MCP Client | 使用标准 MCP client 连接 AI 网关 | 可完成 initialize/list/call |
| 平台下发配置 | 支持接收平台下发的 MCP 配置 | 不手工配置上游密钥 |
| 错误处理 | 按错误码分类处理 | 协议错误不重试、限流按 `retry_after_ms` 重试 |

#### 5.1.3 模型调用配置 (P1-02 配合)

| 任务 | 说明 | 验收条件 |
|---|---|---|
| 网关 URL 配置 | 配置 AI 网关 Base URL | 经网关调用真实模型成功 |
| 认证配置 | 使用平台签发的 Token | 认证通过 |
| Trace 头透传 | 透传 `traceparent` 和业务头 | 网关可观测到完整 Trace |

### 5.2 错误处理需求

| 错误类别 | 网关响应码 | DeepAgent 行为 |
|---|---|---|
| 协议不兼容 | `MCP_PROTOCOL_UNSUPPORTED` | 不重试，标记服务不可用 |
| 鉴权失败 | `MCP_AUTH_DENIED` | 不重试，刷新/申请凭证 |
| 策略拒绝 | `MCP_POLICY_DENIED` | 不绕过；选择其他工具或请求人工审批 |
| 限流 | `MCP_RATE_LIMITED` | 按 `retry_after_ms` 有界重试 |
| 上游超时 | `MCP_UPSTREAM_TIMEOUT` | 按工具幂等性决定一次重试 |
| 模型路由失败 | `AI_ROUTE_UNAVAILABLE` | 使用候选模型或终止 |

### 5.3 安全需求

| 需求 | 说明 |
|---|---|
| 密钥管理 | API Key 通过环境变量或密钥管理服务注入，不硬编码 |
| 敏感信息过滤 | Trace/日志中禁止写入 API Key、Authorization、Prompt、完整响应 |
| 工具参数脱敏 | 工具参数只记录字段名、长度、摘要 hash 或脱敏值 |
| 身份头信任 | 不伪造 `X-Agent-*` 头，由可信入口注入 |

---

## 6. 验收标准

### 6.1 P1 完成门槛

一个真实 DeepAgent 在真实智能体平台测试租户中，经 AI 网关完成至少：

- [ ] 一次模型调用（`gen_ai.chat` Span 可观测）
- [ ] 一次 MCP 工具调用（`mcp.tools.call` Span 可观测）
- [ ] 从平台 `agent_run_id` 可以定位到完整 Trace
- [ ] Trace 中包含模型成本、工具结果摘要与策略决策

### 6.2 验收检查清单

| 检查项 | 验收标准 |
|---|---|
| 模型调用 | DeepAgent 经 AI 网关调用真实模型，路由与费用均可观测 |
| MCP 调用 | DeepAgent 标准 MCP client 可完成 initialize/list/call |
| Trace 完整性 | 一次真实 Run 可在 Grafana 看到完整 parent-child span |
| Span 属性 | plan、LLM、MCP call 都继承根 Trace |
| 错误处理 | 工具失败有可读分类，按错误码正确处理 |
| 安全合规 | Trace/日志中无敏感信息 |

---

## 7. 风险与约束

| 风险 | 影响 | 控制措施 |
|---|---|---|
| DeepAgent 版本兼容性 | 新功能可能与网关协议不兼容 | 锁定稳定版本，定期升级测试 |
| MCP 协议变更 | 标准 MCP 协议更新可能影响对接 | 关注 MCP 标准演进，及时适配 |
| 模型供应商变更 | 网关路由策略变更可能影响模型调用 | 支持候选模型配置 |
| Trace 数据量 | 高并发下 Trace 数据量可能很大 | 配置采样策略 |
| 沙箱安全 | 代码执行可能存在安全风险 | 使用隔离沙箱环境 |

---

## 8. 附录

### 8.1 术语表

| 术语 | 说明 |
|---|---|
| DeepAgent | LangChain 开源的生产级智能体编排框架 |
| Agent Harness | 智能体编排框架，包含规划、记忆、工具调用等能力 |
| MCP | Model Context Protocol，模型上下文协议 |
| OTLP | OpenTelemetry Protocol，可观测性数据传输协议 |
| traceparent | W3C Trace Context 标准头，携带 Trace ID 和 Span ID |
| Sub-agent | 子智能体，由主智能体委派执行特定任务 |

### 8.2 参考资料

- DeepAgent GitHub: `github.com/langchain-ai/deepagents`
- DeepAgent 部署文档: LangChain 官方文档
- MCP 协议规范: `modelcontextprotocol.io`
- OpenTelemetry 规范: `opentelemetry.io`
- 对接联调方案: 本项目 `对接联调方案.md`
