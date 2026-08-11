#!/bin/sh
# DeepAgent 后端启动入口
# 自动将数据文件中的 localhost/127.0.0.1 替换为 host.docker.internal，
# 使容器内能访问宿主机上的模型网关和 MCP 服务

set -e

DATA_DIR="${DEEPAGENT_DATA_DIR:-/app/data}"

# 通用替换：将 localhost 和 127.0.0.1 替换为 host.docker.internal
# 适用于任意端口的服务（模型网关、MCP 服务、OTel 等）
for f in config.json mcp_servers.json apps.json skills.json; do
    if [ -f "$DATA_DIR/$f" ]; then
        sed -i 's|127\.0\.0\.1|host.docker.internal|g' "$DATA_DIR/$f"
        sed -i 's|localhost|host.docker.internal|g' "$DATA_DIR/$f"
    fi
done

exec python -m deepagents.main
