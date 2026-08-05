#!/bin/bash

# DeepAgent MCP 测试脚本
# 用法: ./scripts/test-mcp.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# 加载环境变量
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

MCP_PORT="${MCP_ENDPOINT_PORT:-18801}"
MCP_URL="http://localhost:${MCP_PORT}"

echo "========================================="
echo "MCP 工具调用测试"
echo "========================================="
echo ""

# 测试 1: 初始化 MCP 连接
echo "1. 测试 MCP initialize..."
INIT_RESPONSE=$(curl -s -X POST "$MCP_URL" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${AGENT_RUNTIME_TOKEN:-dev-token}" \
  -H "X-Agent-Run-Id: test-run-$(date +%s)" \
  -d '{
    "jsonrpc": "2.0",
    "method": "initialize",
    "params": {
      "protocolVersion": "2024-11-05",
      "capabilities": {},
      "clientInfo": {
        "name": "deepagent-test",
        "version": "1.0.0"
      }
    },
    "id": 1
  }')

if echo "$INIT_RESPONSE" | grep -q "result"; then
    echo "   ✓ MCP initialize 成功"
    echo "   响应: $INIT_RESPONSE"
else
    echo "   ✗ MCP initialize 失败"
    echo "   响应: $INIT_RESPONSE"
fi

echo ""

# 测试 2: 列出可用工具
echo "2. 测试 tools/list..."
LIST_RESPONSE=$(curl -s -X POST "$MCP_URL" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${AGENT_RUNTIME_TOKEN:-dev-token}" \
  -H "X-Agent-Run-Id: test-run-$(date +%s)" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/list",
    "params": {},
    "id": 2
  }')

if echo "$LIST_RESPONSE" | grep -q "result"; then
    echo "   ✓ tools/list 成功"
    echo "   响应: $LIST_RESPONSE"
else
    echo "   ✗ tools/list 失败"
    echo "   响应: $LIST_RESPONSE"
fi

echo ""
echo "========================================="
echo "测试完成"
echo "========================================="
