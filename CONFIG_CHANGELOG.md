# 配置变更日志

## 2026-08-04 - 初始部署配置

### 端口配置

为避免与常用端口冲突，重新分配了服务端口：

| 服务 | 原端口 | 新端口 | 说明 |
|-----|--------|--------|------|
| Agent API | 8000 | 18800 | 智能体 API 接口 |
| MCP Endpoint | 8001 | 18801 | MCP 协议端点 |
| Sandbox | 8002 | 18802 | 沙箱服务 |

### 模型配置

```bash
MODEL_BASE_URL=http://127.0.0.1:8080/max01/v1
MODEL_API_KEY=dzyxwyk1234123124
MODEL_NAME=max01
MODEL_TIMEOUT=60
MODEL_MAX_RETRIES=3
```

**重要**：`MODEL_BASE_URL` 必须包含 `/v1` 路径，否则会返回 404 错误。

### MCP 配置

```bash
MCP_GATEWAY_URL=http://localhost:8080/mcp-servers/12306http
MCP_SERVICE_ID=qmtfSumOor7G2t2S552gL
AGENT_RUNTIME_TOKEN=
APP_ID=deepagent-dev
```

### 网络代理配置

```bash
NO_PROXY=127.0.0.1,localhost
```

**原因**：本地环境可能存在 HTTP 代理，会拦截本地网关请求。通过设置 `NO_PROXY` 绕过本地地址。

### Trace 配置

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_SERVICE_NAME=deepagent-dev
OTEL_SAMPLING_RATE=1.0
```

### 关键修复

1. **404 错误修复**：`MODEL_BASE_URL` 从 `http://127.0.0.1:8080/max01` 修改为 `http://127.0.0.1:8080/max01/v1`
2. **代理问题修复**：在启动脚本中添加 `NO_PROXY` 配置，绕过本地代理
3. **E2E 测试修复**：修复 `e2e_test.py` 中的 `httpx.AsyncClient` 初始化，添加 `base_url` 参数

### 验证结果

端到端验证全部通过：
- ✓ 健康检查
- ✓ 聊天完成接口
- ✓ MCP 工具列表
- ✓ MCP 工具调用

### 相关文件

- `.env` - 环境变量配置
- `scripts/start.sh` - 启动脚本
- `scripts/verify.sh` - 验证脚本
- `deepagents/libs/deepagents/scripts/e2e_test.py` - 端到端测试
- `deepagents/libs/deepagents/deepagents/server.py` - FastAPI 服务器
