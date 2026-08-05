#!/usr/bin/env python3
"""End-to-end test script for DeepAgent integration.

This script validates the complete call chain from client to AI Gateway,
including trace propagation and error handling.
"""

import asyncio
import json
import os
import sys
import time
from typing import Dict, Any

import httpx
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

# Configuration
BASE_URL = os.getenv("DEEPAGENT_URL", "http://localhost:18800")
API_KEY = os.getenv("DEEPAGENT_API_KEY", "test-key")


def setup_tracing():
    """Setup OpenTelemetry tracing for testing."""
    provider = TracerProvider()
    processor = SimpleSpanProcessor(ConsoleSpanExporter())
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)
    return trace.get_tracer(__name__)


async def test_health_check(client: httpx.AsyncClient) -> bool:
    """Test health check endpoint."""
    print("\n=== Test 1: Health Check ===")
    try:
        response = await client.get("/health")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data["status"] == "healthy", f"Expected healthy status, got {data}"
        print("✓ Health check passed")
        return True
    except Exception as e:
        print(f"✗ Health check failed: {e}")
        return False


async def test_chat_completion(client: httpx.AsyncClient, tracer) -> bool:
    """Test chat completion with trace propagation."""
    print("\n=== Test 2: Chat Completion ===")
    try:
        # Create a span for this test
        with tracer.start_as_current_span("e2e_test_chat_completion") as span:
            # Inject trace context into headers
            headers = {}
            TraceContextTextMapPropagator().inject(headers)
            
            # Add required headers
            headers.update({
                "Authorization": f"Bearer {API_KEY}",
                "X-Agent-Platform": "e2e-test",
                "X-Agent-Application-Id": "test-app",
                "X-Agent-Run-Id": f"test-run-{int(time.time())}",
            })
            
            request_data = {
                "model": "max01",
                "messages": [
                    {"role": "user", "content": "Hello, this is an E2E test"}
                ],
                "stream": False,
            }
            
            print(f"Request headers: {json.dumps(headers, indent=2)}")
            print(f"Request data: {json.dumps(request_data, indent=2)}")
            
            response = await client.post(
                "/v1/chat/completions",
                json=request_data,
                headers=headers,
                timeout=30.0
            )
            
            print(f"Response status: {response.status_code}")
            print(f"Response headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"Response data: {json.dumps(data, indent=2, ensure_ascii=False)}")
                
                # Verify response structure
                assert "id" in data, "Missing 'id' in response"
                assert "choices" in data, "Missing 'choices' in response"
                assert len(data["choices"]) > 0, "Empty choices"
                assert "message" in data["choices"][0], "Missing 'message' in choice"
                
                # Verify trace context in response
                response_traceparent = response.headers.get("traceparent")
                if response_traceparent:
                    print(f"✓ Trace context propagated: {response_traceparent}")
                
                print("✓ Chat completion passed")
                span.set_attribute("test.status", "success")
                return True
            else:
                print(f"✗ Chat completion failed with status {response.status_code}")
                print(f"Response: {response.text}")
                span.set_attribute("test.status", "failed")
                span.set_attribute("test.error", response.text)
                return False
                
    except Exception as e:
        print(f"✗ Chat completion failed: {e}")
        span.set_attribute("test.status", "error")
        span.set_attribute("test.error", str(e))
        return False


async def test_mcp_tools_list(client: httpx.AsyncClient, tracer) -> bool:
    """Test MCP tools/list endpoint."""
    print("\n=== Test 3: MCP Tools List ===")
    try:
        with tracer.start_as_current_span("e2e_test_mcp_tools_list") as span:
            headers = {}
            TraceContextTextMapPropagator().inject(headers)
            headers.update({
                "Authorization": f"Bearer {API_KEY}",
                "X-Agent-Platform": "e2e-test",
                "X-Agent-Application-Id": "test-app",
                "X-Agent-Run-Id": f"test-run-{int(time.time())}",
            })
            
            request_data = {
                "jsonrpc": "2.0",
                "method": "tools/list",
                "params": {},
                "id": 1
            }
            
            print(f"Request: {json.dumps(request_data, indent=2)}")
            
            response = await client.post(
                "/mcp",
                json=request_data,
                headers=headers,
                timeout=10.0
            )
            
            print(f"Response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"Response: {json.dumps(data, indent=2)}")
                
                assert "result" in data, "Missing 'result' in response"
                assert "tools" in data["result"], "Missing 'tools' in result"
                
                print(f"✓ Found {len(data['result']['tools'])} tools")
                span.set_attribute("test.status", "success")
                span.set_attribute("test.tools_count", len(data["result"]["tools"]))
                return True
            else:
                print(f"✗ MCP tools/list failed: {response.text}")
                span.set_attribute("test.status", "failed")
                return False
                
    except Exception as e:
        print(f"✗ MCP tools/list failed: {e}")
        span.set_attribute("test.status", "error")
        span.set_attribute("test.error", str(e))
        return False


async def test_mcp_tools_call(client: httpx.AsyncClient, tracer) -> bool:
    """Test MCP tools/call endpoint."""
    print("\n=== Test 4: MCP Tools Call ===")
    try:
        with tracer.start_as_current_span("e2e_test_mcp_tools_call") as span:
            headers = {}
            TraceContextTextMapPropagator().inject(headers)
            headers.update({
                "Authorization": f"Bearer {API_KEY}",
                "X-Agent-Platform": "e2e-test",
                "X-Agent-Application-Id": "test-app",
                "X-Agent-Run-Id": f"test-run-{int(time.time())}",
            })
            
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
                "id": 2
            }
            
            print(f"Request: {json.dumps(request_data, indent=2)}")
            
            response = await client.post(
                "/mcp",
                json=request_data,
                headers=headers,
                timeout=10.0
            )
            
            print(f"Response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"Response: {json.dumps(data, indent=2, ensure_ascii=False)}")
                
                assert "result" in data, "Missing 'result' in response"
                
                print("✓ MCP tools/call passed")
                span.set_attribute("test.status", "success")
                return True
            else:
                print(f"✗ MCP tools/call failed: {response.text}")
                span.set_attribute("test.status", "failed")
                return False
                
    except Exception as e:
        print(f"✗ MCP tools/call failed: {e}")
        span.set_attribute("test.status", "error")
        span.set_attribute("test.error", str(e))
        return False


async def main():
    """Run all E2E tests."""
    print("=" * 60)
    print("DeepAgent E2E Test Suite")
    print("=" * 60)
    print(f"Target URL: {BASE_URL}")
    print(f"API Key: {API_KEY[:10]}...")
    
    tracer = setup_tracing()
    
    async with httpx.AsyncClient(base_url=BASE_URL) as client:
        results = []
        
        # Test 1: Health check
        results.append(await test_health_check(client))
        
        # Test 2: Chat completion
        results.append(await test_chat_completion(client, tracer))
        
        # Test 3: MCP tools list
        results.append(await test_mcp_tools_list(client, tracer))
        
        # Test 4: MCP tools call
        results.append(await test_mcp_tools_call(client, tracer))
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Passed: {passed}/{total}")
    
    if passed == total:
        print("✓ All tests passed!")
        return 0
    else:
        print(f"✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
