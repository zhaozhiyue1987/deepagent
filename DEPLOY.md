# DeepAgent 智能体应用平台 - 部署手册

## 一、环境要求

| 组件 | 版本要求 | 说明 |
|------|---------|------|
| Docker Desktop | 4.30+ | macOS / Windows / Linux 均可 |
| Docker Engine | 24+ | 随 Docker Desktop 安装 |
| Docker Compose | v2+ | 随 Docker Desktop 安装 |
| 可用内存 | ≥ 4GB | 建议分配 4-8GB 给 Docker |
| 可用磁盘 | ≥ 2GB | 镜像 + 数据卷 |

### 验证环境

```bash
docker --version          # Docker version 24+
docker compose version    # Docker Compose version v2+
```

---

## 二、快速部署（Docker Desktop 一键启动）

### 2.1 获取代码

```bash
git clone https://github.com/zhaozhiyue1987/deepagent.git
cd deepagent
git checkout webui
```

### 2.2 配置环境变量

编辑项目根目录的 `.env` 文件：

```bash
# 模型网关地址（宿主机上的 AI 网关）
MODEL_BASE_URL=http://host.docker.internal:8080/max01/v1
MODEL_API_KEY=your_api_key_here
MODEL_NAME=max01
```

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `MODEL_BASE_URL` | AI 模型网关地址 | `http://host.docker.internal:8080/max01/v1` |
| `MODEL_API_KEY` | 模型 API Key | `dzyxwyk1234123124` |
| `MODEL_NAME` | 默认模型名称 | `max01` |

> **`host.docker.internal`** 是 Docker Desktop 提供的特殊域名，指向宿主机。如果你的模型网关运行在宿主机的 `8080` 端口，默认配置无需修改。

### 2.3 构建并启动

```bash
# 构建镜像并后台启动
docker compose up --build -d

# 查看容器状态
docker compose ps
```

### 2.4 访问应用

| 服务 | 地址 | 说明 |
|------|------|------|
| 前端界面 | http://localhost:5173 | Agent Console UI |
| 后端 API | http://localhost:18800 | REST API |
| 健康检查 | http://localhost:18800/health | 返回 `{"status":"healthy"}` |

---

## 三、部署架构

```
┌─────────────────────────────────────────────────────┐
│                   Docker Desktop                     │
│                                                       │
│  ┌─────────────┐         ┌──────────────────────┐   │
│  │  Frontend   │  /api/  │      Backend         │   │
│  │  (Nginx)    │ ──────> │  (FastAPI + Uvicorn) │   │
│  │  :5173→80   │         │  :18800              │   │
│  └─────────────┘         └──────────┬───────────┘   │
│                                     │                 │
│                          ┌──────────▼───────────┐   │
│                          │   deepagent-data     │   │
│                          │   (Docker Volume)    │   │
│                          │  /app/data/          │   │
│                          └──────────────────────┘   │
└─────────────────────────────────────────────────────┘
          │                              │
          │ host.docker.internal:8080    │
          ▼                              ▼
   ┌──────────────┐              ┌──────────────┐
   │  AI 模型网关  │              │  MCP 服务    │
   │  (宿主机)     │              │  (宿主机)     │
   └──────────────┘              └──────────────┘
```

### 端口映射

| 容器端口 | 宿主机端口 | 服务 |
|---------|-----------|------|
| 80 | 5173 | 前端 Nginx |
| 18800 | 18800 | 后端 FastAPI |

### 数据持久化

- **数据卷**：`deepagent-data`（Docker 管理的命名卷）
- **挂载路径**：`/app/data`
- **存储内容**：
  - `apps.json` - 应用配置
  - `mcp_servers.json` - MCP 服务配置
  - `sessions.db` - 会话数据
  - `checkpoints.db` - 会话检查点
  - `config.json` - 系统配置（模型、OTel）

> 首次启动时，镜像内的初始数据会复制到 volume 中。之后所有变更持久化在 volume，容器删除重建后数据仍在。

---

## 四、常用操作

### 4.1 启停管理

```bash
# 启动（后台）
docker compose up -d

# 停止
docker compose down

# 重启
docker compose restart

# 查看日志
docker compose logs -f backend    # 后端日志
docker compose logs -f frontend   # 前端日志

# 查看实时状态
docker compose ps
```

### 4.2 重新构建

代码更新后需要重新构建镜像：

```bash
# 重新构建并启动
docker compose up --build -d

# 仅重新构建后端
docker compose build --no-cache backend

# 仅重新构建前端
docker compose build --no-cache frontend
```

### 4.3 修改配置

**修改模型网关地址**：

1. 编辑 `.env` 文件
2. 重启后端容器：`docker compose restart backend`

**通过 UI 修改**（推荐）：

1. 访问 http://localhost:5173/settings
2. 修改「模型接入」配置
3. 点击「保存」，后端热更新，无需重启

### 4.4 数据管理

```bash
# 查看 volume 位置
docker volume inspect deepagents_deepagent-data

# 备份数据
docker run --rm -v deepagents_deepagent-data:/data -v $(pwd):/backup \
  alpine tar czf /backup/deepagent-data-backup.tar.gz /data

# 恢复数据
docker run --rm -v deepagents_deepagent-data:/data -v $(pwd):/backup \
  alpine tar xzf /backup/deepagent-data-backup.tar.gz -C /

# 清空数据（谨慎！会删除所有应用、会话、MCP 配置）
docker compose down
docker volume rm deepagents_deepagent-data
```

---

## 五、MCP 服务配置说明

### 5.1 容器内访问宿主机 MCP 服务

容器内 `localhost` / `127.0.0.1` 指向容器自身，**不是宿主机**。后端启动时会自动将数据文件中的 `localhost` 和 `127.0.0.1` 替换为 `host.docker.internal`，使容器能访问宿主机上的 MCP 服务。

### 5.2 添加 MCP 服务

1. 在 UI 中进入「MCP 服务」页面
2. 点击「新建 MCP 服务」
3. 填写服务名称、Base URL（如 `http://host.docker.internal:8080/mcp-servers/xxx`）
4. 选择传输类型：`Streamable HTTP` 或 `SSE`
5. 保存后会**自动刷新工具列表**

### 5.3 传输类型说明

| 类型 | 适用场景 | 示例 URL |
|------|---------|---------|
| Streamable HTTP | 新版 MCP 协议 | `http://host:8080/mcp-servers/xxx` |
| SSE | 旧版 SSE MCP 协议 | `http://host:8080/mcp-servers/xxx/sse` |

---

## 六、故障排查

### 6.1 容器无法启动

```bash
# 查看启动日志
docker compose logs backend
docker compose logs frontend

# 常见原因
# 1. 端口被占用：lsof -i :5173 / lsof -i :18800
# 2. .env 文件配置错误
# 3. Docker 内存不足
```

### 6.2 前端能打开但数据加载失败

```bash
# 检查后端健康
curl http://localhost:18800/health

# 检查后端日志
docker compose logs --tail=50 backend

# 常见原因
# 1. 后端未启动完成（等待 5-10 秒）
# 2. 模型网关不可达
# 3. MCP 服务地址错误
```

### 6.3 MCP 工具刷新失败

```bash
# 进入后端容器测试连通性
docker compose exec backend curl -v http://host.docker.internal:8080/

# 常见原因
# 1. MCP 服务未启动
# 2. 防火墙阻止 host.docker.internal
# 3. MCP 服务不支持注入的 traceparent 头（已知问题）
```

### 6.4 AI 对话无响应

```bash
# 检查模型网关连通性
docker compose exec backend curl -v http://host.docker.internal:8080/max01/v1/models

# 检查后端日志中的错误
docker compose logs --tail=100 backend | grep -i error
```

---

## 七、文件结构

```
deepagent/
├── .env                        # 环境变量配置
├── .dockerignore               # Docker 构建排除规则
├── docker-compose.yml          # Docker Compose 编排文件
├── docker/
│   ├── backend/
│   │   ├── Dockerfile          # 后端镜像构建
│   │   ├── entrypoint.sh       # 启动脚本（自动替换 localhost）
│   │   └── requirements.txt    # Python 依赖
│   └── frontend/
│       ├── Dockerfile          # 前端镜像构建（多阶段）
│       └── nginx.conf          # Nginx 配置（路由 + API 代理）
├── deepagents/
│   ├── libs/deepagents/
│   │   ├── deepagents/         # 后端源码
│   │   └── data/               # 初始数据（apps.json 等）
│   └── data/                   # 运行时数据
└── frontend-react/
    └── src/                    # 前端源码
```

---

## 八、生产环境建议

1. **使用 HTTPS**：在 Nginx 前面加一层反向代理（如 Caddy / Traefik）配置 SSL
2. **限制端口暴露**：后端 18800 端口不对外暴露，仅前端 Nginx 对外
3. **数据备份**：定期备份 `deepagent-data` volume
4. **资源限制**：在 docker-compose.yml 中添加 `deploy.resources.limits`
5. **日志收集**：配置 Docker 日志驱动，集中收集容器日志
6. **模型网关安全**：API Key 不要硬编码在 .env，使用 Docker Secrets 或环境变量注入

---

## 九、联系我们

- **仓库地址**：https://github.com/zhaozhiyue1987/deepagent
- **分支**：`webui`
- **问题反馈**：通过 GitHub Issues 提交
