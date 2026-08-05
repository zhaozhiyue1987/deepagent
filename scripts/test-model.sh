#!/bin/bash

# DeepAgent 模型调用测试脚本
# 用法: ./scripts/test-model.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# 加载环境变量
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

AGENT_PORT="${AGENT_API_PORT:-18800}"
AGENT_URL="http://localhost:${AGENT_PORT}"

echo "========================================="
echo "模型调用测试"
echo "========================================="
echo ""

# 测试模型调用
echo "测试模型调用（通过 AI 网关）..."
MODEL_RESPONSE=$(curl -s -X POST "$AGENT_URL/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${MODEL_API_KEY:-dev-token}" \
  -H "traceparent: 00-$(openssl rand -hex 16)-$(openssl rand -hex 8)-01" \
  -H "X-Agent-Run-Id: test-run-$(date +%s)" \
  -H "X-Agent-Platform: deepagent" \
  -H "X-Agent-Application-Id: ${APP_ID:-test-app}" \
  -d "{
    \"model\": \"${MODEL_NAME:-enterprise-chat}\",
    \"messages\": [
      {\"role\": \"user\", \"content\": \"你好，请简单介绍一下你自己\"}
    ],
    \"stream\": false
  }")

if echo "$MODEL_RESPONSE" | grep -q "choices"; then
    echo "   ✓ 模型调用成功"
    echo ""
    echo "   响应内容:"
    echo "$MODEL_RESPONSE" | jq -r '.choices[0].message.content' 2>/dev/null || echo "$MODEL_RESPONSE"
    echo ""
    
    # 显示 Token 使用情况
    if echo "$MODEL_RESPONSE" | grep -q "usage"; then
        echo "   Token 使用:"
        echo "$MODEL_RESPONSE" | jq '.usage' 2>/dev/null || echo "无法解析"
    fi
else
    echo "   ✗ 模型调用失败"
    echo "   响应: $MODEL_RESPONSE"
fi

echo ""
echo "========================================="
echo "测试完成"
echo "========================================="
