# DeepAgent 开源部署项目

基于 DeepAgent 开源智能体编排平台，与 AI 网关对接联调的智能体应用项目。

## 项目概述

本项目负责：
- DeepAgent 开源平台部署
- 智能体编排配置
- MCP Client 接入（连接 AI 网关）
- OpenTelemetry Trace 埋点

**不负责**：
- AI 网关搭建（由其他项目负责）
- 智能体应用平台搭建（由其他项目负责）

## 快速开始

### 1. 环境要求

- Python >= 3.10
- Node.js >= 18
- Docker >= 24.0
- Docker Compose >= 2.20
- Git >= 2.30

### 2. 配置环境变量

```bash
# 编辑 .env 文件，填入实际配置
# 主要配置项：
# - MODEL_BASE_URL: 模型服务地址（如 http://127.0.0.1:8080/max01/v1）
# - MODEL_API_KEY: 平台签发的 API Token
# - MODEL_NAME: 模型名称（如 max01）
# - MCP_GATEWAY_URL: MCP 网关地址
# - AGENT_RUNTIME_TOKEN: Agent 运行时 Token
# - APP_ID: 应用 ID
# - NO_PROXY: 网络代理绕过配置（127.0.0.1,localhost）
```

**重要配置说明：**

1. **模型服务地址**：必须包含 `/v1` 路径，例如 `http://127.0.0.1:8080/max01/v1`
2. **网络代理**：如果本地有 HTTP 代理，需要配置 `NO_PROXY=127.0.0.1,localhost` 绕过本地网关

### 3. 启动服务

**方式一：Python 直接启动（推荐开发环境）**

```bash
# 使用启动脚本
bash scripts/start.sh python

# 或手动启动
cd deepagents/libs/deepagents
source .venv/bin/activate
export NO_PROXY="127.0.0.1,localhost"
python -m deepagents.main
```

**方式二：Docker 启动（推荐生产环境）**

```bash
# 启动基础服务（DeepAgent）
docker-compose -f docker-compose.dev.yml up -d

# 启动完整服务（包含沙箱和 OTel Collector）
docker-compose -f docker-compose.dev.yml --profile sandbox --profile tracing up -d
```

### 4. 验证服务

**快速验证：**

```bash
# 运行快速验证（检查基本功能）
bash scripts/verify.sh quick

# 或运行完整验证（包含端到端测试）
bash scripts/verify.sh full
```

**手动验证：**

```bash
# 检查服务状态
docker-compose -f docker-compose.dev.yml ps

# 查看日志
docker-compose -f docker-compose.dev.yml logs -f deepagent

# 健康检查
curl http://localhost:18800/health

# 测试聊天接口
curl -X POST http://localhost:18800/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "traceparent: 00-12345678901234567890123456789012-1234567890123456-01" \
  -d '{"model": "max01","messages": [{"role": "user", "content": "Hello"}]}'

# 测试 MCP 工具列表
curl -X POST http://localhost:18800/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc": "2.0","method": "tools/list","params": {},"id": 1}'
```

## 服务端口

| 服务 | 端口 | 说明 |
|-----|------|------|
| Agent API | 18800 | 智能体 API 接口 |
| MCP Endpoint | 18801 | MCP 协议端点 |
| Sandbox | 18802 | 沙箱服务（可选） |
| OTLP gRPC | 4317 | OpenTelemetry Collector（可选） |
| OTLP HTTP | 4318 | OpenTelemetry Collector HTTP（可选） |

## 目录结构

```
deepagents/
├── AGENTS.md              # 智能体指令集
├── mcp.json              # MCP 服务配置
├── .env                  # 环境变量（不提交到 Git）
├── .env.example          # 环境变量示例
├── docker-compose.dev.yml # Docker Compose 配置
├── config/               # 配置文件目录
│   └── otel-collector-config.yaml
├── skills/               # 技能文件目录
│   └── travel-assistant.md
├── scripts/              # 脚本目录
├── data/                 # 数据目录（运行时生成）
└── README.md             # 本文件
```

## 核心配置

### AGENTS.md
定义智能体的角色、行为准则、错误处理策略等。

### mcp.json
配置 MCP 服务连接，指向 AI 网关的 MCP 端点。

### .env
环境变量配置，包含：
- 模型调用配置（MODEL_BASE_URL, MODEL_API_KEY）
- MCP 配置（MCP_GATEWAY_URL, AGENT_RUNTIME_TOKEN）
- Trace 配置（OTEL_EXPORTER_OTLP_ENDPOINT）
- 端口配置（18800, 18801, 18802）

## 对接说明

### 与 AI 网关对接

1. **模型调用**：通过 `/v1/chat/completions` 接口，经 AI 网关路由到模型供应商
2. **MCP 工具调用**：通过 MCP Streamable HTTP 协议，调用 AI 网关提供的工具服务
3. **Trace 透传**：所有请求携带 `traceparent` 头，确保调用链可追踪

### 错误处理

| 错误类型 | 处理方式 |
|---------|---------|
| MCP_PROTOCOL_UNSUPPORTED | 不重试，标记服务不可用 |
| MCP_AUTH_DENIED | 不重试，提示刷新凭证 |
| MCP_POLICY_DENIED | 不绕过，选择其他工具或请求人工审批 |
| MCP_RATE_LIMITED | 按 retry_after_ms 有界重试 |
| MCP_UPSTREAM_TIMEOUT | 根据幂等性决定是否重试 |
| AI_ROUTE_UNAVAILABLE | 使用候选模型或终止 |

## 开发计划

### P1 阶段（已完成）

- [x] 项目骨架搭建
- [x] 配置文件创建
- [x] DeepAgent 部署与启动
- [x] MCP Client 接入测试
- [x] OTel Trace 埋点
- [x] 与 AI 网关联调
- [x] 端到端验证通过

### 验收标准

- [x] 完成至少一次模型调用（经 AI 网关）
- [x] 完成至少一次 MCP 工具调用
- [x] Trace 可在 Grafana 中查询
- [x] 从 agent_run_id 可定位完整调用链

## 相关文档

- [DeepAgent 开源部署需求文档](./DeepAgent开源部署需求文档.md)
- [对接联调方案](./对接联调方案.md)
- [端口占用报告](./port-occupancy-report-2026-08-04.md)

## 注意事项

1. **Python 版本**：当前系统 Python 3.9.6 不满足要求（>= 3.10），需要升级
2. **敏感信息**：`.env` 文件包含敏感信息，已添加到 `.gitignore`，不要提交到 Git
3. **端口冲突**：已避免使用常用端口（8000, 8001, 8002），改用 18800, 18801, 18802
4. **AI 网关地址**：示例中使用 `ai-gateway.example.com`，实际部署时需要替换为真实地址

## 许可证

本项目基于 DeepAgent 开源项目，遵循原项目许可证。
