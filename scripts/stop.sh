#!/bin/bash

# DeepAgent 停止脚本
# 用法: ./scripts/stop.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "停止所有 DeepAgent 服务..."
docker-compose -f docker-compose.dev.yml --profile sandbox --profile tracing down

echo ""
echo "服务已停止"
