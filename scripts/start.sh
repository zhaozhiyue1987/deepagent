#!/bin/bash

# DeepAgent 启动脚本
# 用法: ./scripts/start.sh [mode] [profile]
# mode: python (默认) 或 docker
# profile: 可选，支持 basic, sandbox, tracing, all (仅 docker 模式)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# 加载环境变量
if [ -f .env ]; then
    echo "加载环境变量..."
    export $(grep -v '^#' .env | xargs)
else
    echo "警告: .env 文件不存在，使用默认配置"
fi

# 确定启动模式
MODE="${1:-python}"
PROFILE="${2:-basic}"

case "$MODE" in
    python)
        echo "启动 Python 服务器..."
        
        # 检查虚拟环境
        VENV_DIR="deepagents/libs/deepagents/.venv"
        if [ ! -d "$VENV_DIR" ]; then
            echo "错误: 虚拟环境不存在，请先运行 setup.sh"
            exit 1
        fi
        
        # 激活虚拟环境
        source "$VENV_DIR/bin/activate"
        
        # 强制设置 NO_PROXY 绕过本地网关的 HTTP 代理
        export NO_PROXY="127.0.0.1,localhost"
        export no_proxy="127.0.0.1,localhost"
        
        # 设置环境变量
        export HOST="${HOST:-0.0.0.0}"
        export PORT="${PORT:-18800}"
        export RELOAD="${RELOAD:-false}"
        
        echo "启动 FastAPI 服务器..."
        echo "  地址: http://${HOST}:${PORT}"
        echo "  热重载: ${RELOAD}"
        
        # 启动服务器
        python -m deepagents.main
        ;;
    docker)
        case "$PROFILE" in
            basic)
                echo "启动基础服务（DeepAgent）..."
                docker-compose -f docker-compose.dev.yml up -d deepagent
                ;;
            sandbox)
                echo "启动服务（包含沙箱）..."
                docker-compose -f docker-compose.dev.yml --profile sandbox up -d
                ;;
            tracing)
                echo "启动服务（包含 OTel 追踪）..."
                docker-compose -f docker-compose.dev.yml --profile tracing up -d
                ;;
            all)
                echo "启动完整服务（DeepAgent + 沙箱 + OTel 追踪）..."
                docker-compose -f docker-compose.dev.yml --profile sandbox --profile tracing up -d
                ;;
            *)
                echo "用法: $0 docker [basic|sandbox|tracing|all]"
                echo "  basic    - 仅启动 DeepAgent（默认）"
                echo "  sandbox  - 启动 DeepAgent + 沙箱服务"
                echo "  tracing  - 启动 DeepAgent + OTel 追踪"
                echo "  all      - 启动所有服务"
                exit 1
                ;;
        esac
        
        echo ""
        echo "服务启动完成！"
        echo ""
        echo "服务端口："
        echo "  - Agent API:    http://localhost:18800"
        echo "  - MCP Endpoint: http://localhost:18801"
        if [ "$PROFILE" = "sandbox" ] || [ "$PROFILE" = "all" ]; then
            echo "  - Sandbox:      http://localhost:18802"
        fi
        if [ "$PROFILE" = "tracing" ] || [ "$PROFILE" = "all" ]; then
            echo "  - OTLP gRPC:    localhost:4317"
            echo "  - OTLP HTTP:    http://localhost:4318"
        fi
        echo ""
        echo "查看日志: docker-compose -f docker-compose.dev.yml logs -f"
        echo "停止服务: ./scripts/stop.sh"
        ;;
    *)
        echo "用法: $0 [python|docker] [profile]"
        echo ""
        echo "模式:"
        echo "  python  - 直接启动 Python 服务器（默认）"
        echo "  docker  - 使用 Docker Compose 启动"
        echo ""
        echo "Profile (仅 docker 模式):"
        echo "  basic    - 仅启动 DeepAgent（默认）"
        echo "  sandbox  - 启动 DeepAgent + 沙箱服务"
        echo "  tracing  - 启动 DeepAgent + OTel 追踪"
        echo "  all      - 启动所有服务"
        exit 1
        ;;
esac
