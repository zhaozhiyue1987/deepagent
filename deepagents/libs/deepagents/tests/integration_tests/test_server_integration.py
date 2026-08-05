"""Integration tests for DeepAgent server."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import json

from deepagents.server import app
from deepagents.otel_config import init_tracer
from deepagents.error_handler import init_error_handler


@pytest.fixture
def client():
    """Create test client."""
    # Initialize components for testing
    init_tracer(service_name="deepagent-test", otlp_endpoint="http://localhost:4317")
    init_error_handler(max_retries=3)
    
    return TestClient(app)


@pytest.fixture
def mock_agent():
    """Mock DeepAgent for testing."""
    with patch('deepagents.server.create_deep_agent') as mock:
        agent_instance = MagicMock()
        agent_instance.ainvoke.return_value = {
            "messages": [MagicMock(content="Test response")]
        }
        mock.return_value = agent_instance
        yield agent_instance


def test_health_endpoint(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "deepagent"


def test_chat_completions(client, mock_agent):
    """Test chat completions endpoint."""
    request_data = {
        "model": "max01",
        "messages": [
            {"role": "user", "content": "Hello"}
        ],
        "stream": False
    }
    
    headers = {
        "traceparent": "00-12345678901234567890123456789012-1234567890123456-01",
        "X-Agent-Run-Id": "test-run-123",
        "X-Agent-Platform": "test-platform",
        "X-Agent-Application-Id": "test-app"
    }
    
    response = client.post("/v1/chat/completions", json=request_data, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify response structure
    assert "id" in data
    assert "object" in data
    assert data["object"] == "chat.completion"
    assert "created" in data
    assert "model" in data
    assert data["model"] == "max01"
    assert "choices" in data
    assert len(data["choices"]) > 0
    assert "message" in data["choices"][0]
    assert "content" in data["choices"][0]["message"]
    assert "usage" in data
    
    # Verify trace headers in response
    assert "X-Request-Id" in response.headers
    
    # Verify agent was called
    mock_agent.ainvoke.assert_called_once()


def test_chat_completions_without_trace_headers(client, mock_agent):
    """Test chat completions without trace headers."""
    request_data = {
        "model": "max01",
        "messages": [
            {"role": "user", "content": "Hello"}
        ],
        "stream": False
    }
    
    response = client.post("/v1/chat/completions", json=request_data)
    
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "choices" in data


def test_mcp_initialize(client):
    """Test MCP initialize method."""
    request_data = {
        "jsonrpc": "2.0",
        "method": "initialize",
        "params": {},
        "id": 1
    }
    
    headers = {
        "traceparent": "00-12345678901234567890123456789012-1234567890123456-01",
        "X-Agent-Run-Id": "test-run-123"
    }
    
    response = client.post("/mcp", json=request_data, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["jsonrpc"] == "2.0"
    assert data["id"] == 1
    assert "result" in data
    assert "protocolVersion" in data["result"]
    assert "capabilities" in data["result"]
    assert "serverInfo" in data["result"]


def test_mcp_tools_list(client):
    """Test MCP tools/list method."""
    request_data = {
        "jsonrpc": "2.0",
        "method": "tools/list",
        "params": {},
        "id": 2
    }
    
    headers = {
        "traceparent": "00-12345678901234567890123456789012-1234567890123456-01",
        "X-Agent-Run-Id": "test-run-123"
    }
    
    response = client.post("/mcp", json=request_data, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["jsonrpc"] == "2.0"
    assert data["id"] == 2
    assert "result" in data
    assert "tools" in data["result"]
    assert isinstance(data["result"]["tools"], list)
    
    if len(data["result"]["tools"]) > 0:
        tool = data["result"]["tools"][0]
        assert "name" in tool
        assert "description" in tool
        assert "inputSchema" in tool


def test_mcp_tools_call(client):
    """Test MCP tools/call method."""
    request_data = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": "query_train_tickets",
            "arguments": {
                "from": "Beijing",
                "to": "Shanghai",
                "date": "2026-08-05"
            }
        },
        "id": 3
    }
    
    headers = {
        "traceparent": "00-12345678901234567890123456789012-1234567890123456-01",
        "X-Agent-Run-Id": "test-run-123"
    }
    
    response = client.post("/mcp", json=request_data, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["jsonrpc"] == "2.0"
    assert data["id"] == 3
    assert "result" in data
    assert "content" in data["result"]


def test_mcp_unknown_method(client):
    """Test MCP with unknown method."""
    request_data = {
        "jsonrpc": "2.0",
        "method": "unknown/method",
        "params": {},
        "id": 4
    }
    
    response = client.post("/mcp", json=request_data)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["jsonrpc"] == "2.0"
    assert data["id"] == 4
    assert "error" in data
    assert data["error"]["code"] == -32601


def test_chat_completions_with_error(client):
    """Test chat completions with agent error."""
    with patch('deepagents.server.create_deep_agent') as mock_create:
        agent_instance = MagicMock()
        agent_instance.ainvoke.side_effect = Exception("Test error")
        mock_create.return_value = agent_instance
        
        request_data = {
            "model": "max01",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
            "stream": False
        }
        
        response = client.post("/v1/chat/completions", json=request_data)
        
        assert response.status_code == 500
        data = response.json()
        assert "detail" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
