#!/bin/bash

# DeepAgent 端到端验证脚本
# 用法: ./scripts/verify.sh [mode]
# mode: quick (默认) 或 full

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

MODE="${1:-quick}"
BASE_URL="${DEEPAGENT_URL:-http://localhost:18800}"

echo "=========================================="
echo "DeepAgent 端到端验证"
echo "=========================================="
echo "目标地址: $BASE_URL"
echo "验证模式: $MODE"
echo ""

# 检查虚拟环境
VENV_DIR="deepagents/libs/deepagents/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "错误: 虚拟环境不存在，请先运行 setup.sh"
    exit 1
fi

# 激活虚拟环境
source "$VENV_DIR/bin/activate"

# 检查服务是否运行
echo "检查服务状态..."
if ! curl -s -f "$BASE_URL/health" > /dev/null; then
    echo "错误: 服务未运行或无法访问"
    echo "请先启动服务: ./scripts/start.sh"
    exit 1
fi
echo "✓ 服务运行正常"
echo ""

case "$MODE" in
    quick)
        echo "执行快速验证..."
        echo ""
        
        # 测试 1: Health check
        echo "1. 健康检查..."
        RESPONSE=$(curl -s "$BASE_URL/health")
        if echo "$RESPONSE" | grep -q "healthy"; then
            echo "   ✓ 健康检查通过"
        else
            echo "   ✗ 健康检查失败"
            exit 1
        fi
        echo ""
        
        # 测试 2: Create app
        echo "2. 创建应用..."
        RESPONSE=$(curl -s -X POST "$BASE_URL/v1/apps" \
            -H "Content-Type: application/json" \
            -d '{
                "name": "E2E Test App",
                "description": "End-to-end test application",
                "model": "max01",
                "system_prompt": "You are a helpful assistant."
            }')
        
        APP_ID=$(echo "$RESPONSE" | grep -o '"app_id":"[^"]*"' | cut -d'"' -f4)
        if [ -n "$APP_ID" ]; then
            echo "   ✓ 应用创建成功: $APP_ID"
        else
            echo "   ✗ 应用创建失败"
            echo "   响应: $RESPONSE"
            exit 1
        fi
        echo ""
        
        # 测试 3: Activate app
        echo "3. 激活应用..."
        RESPONSE=$(curl -s -X POST "$BASE_URL/v1/apps/$APP_ID/activate")
        if echo "$RESPONSE" | grep -q '"status":"active"'; then
            echo "   ✓ 应用激活成功"
        else
            echo "   ✗ 应用激活失败"
            echo "   响应: $RESPONSE"
            exit 1
        fi
        echo ""
        
        # 测试 4: Chat completion
        echo "4. 聊天完成接口..."
        RESPONSE=$(curl -s -X POST "$BASE_URL/v1/chat/completions" \
            -H "Content-Type: application/json" \
            -H "traceparent: 00-12345678901234567890123456789012-1234567890123456-01" \
            -d "{
                \"model\": \"max01\",
                \"messages\": [{\"role\": \"user\", \"content\": \"Hello\"}],
                \"stream\": false,
                \"app_id\": \"$APP_ID\"
            }")
        
        if echo "$RESPONSE" | grep -q "choices"; then
            echo "   ✓ 聊天完成接口正常"
        else
            echo "   ✗ 聊天完成接口失败"
            echo "   响应: $RESPONSE"
            exit 1
        fi
        echo ""
        
        # 测试 5: MCP tools list
        echo "5. MCP 工具列表..."
        RESPONSE=$(curl -s -X POST "$BASE_URL/mcp" \
            -H "Content-Type: application/json" \
            -H "traceparent: 00-12345678901234567890123456789012-1234567890123456-01" \
            -d '{
                "jsonrpc": "2.0",
                "method": "tools/list",
                "params": {},
                "id": 1
            }')
        
        if echo "$RESPONSE" | grep -q "tools"; then
            echo "   ✓ MCP 工具列表正常"
        else
            echo "   ✗ MCP 工具列表失败"
            echo "   响应: $RESPONSE"
            exit 1
        fi
        echo ""
        
        # 测试 6: Cleanup
        echo "6. 清理测试数据..."
        curl -s -X POST "$BASE_URL/v1/apps/$APP_ID/deactivate" > /dev/null
        curl -s -X DELETE "$BASE_URL/v1/apps/$APP_ID" > /dev/null
        echo "   ✓ 清理完成"
        echo ""
        
        echo "=========================================="
        echo "✓ 快速验证全部通过"
        echo "=========================================="
        ;;
        
    full)
        echo "执行完整验证..."
        echo ""
        
        # 运行 Python E2E 测试
        echo "运行 Python E2E 测试脚本..."
        python deepagents/libs/deepagents/scripts/e2e_test.py
        
        if [ $? -eq 0 ]; then
            echo ""
            echo "=========================================="
            echo "✓ 完整验证全部通过"
            echo "=========================================="
        else
            echo ""
            echo "=========================================="
            echo "✗ 验证失败"
            echo "=========================================="
            exit 1
        fi
        ;;
        
    *)
        echo "用法: $0 [quick|full]"
        echo "  quick - 快速验证基本功能（默认）"
        echo "  full  - 完整验证所有功能"
        exit 1
        ;;
esac
