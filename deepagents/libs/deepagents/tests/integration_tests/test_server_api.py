"""Integration tests for Server API endpoints."""

import pytest
from fastapi.testclient import TestClient

from deepagents.server import app, app_manager, agent_factory, session_manager
from deepagents.app_manager import AppManager
from deepagents.agent_factory import AgentFactory
from deepagents.session_manager import SessionManager


@pytest.fixture
def client(tmp_path):
    """Create test client with initialized managers."""
    # Manually initialize managers for testing
    import deepagents.server as server_module
    server_module.app_manager = AppManager(storage_path=str(tmp_path / "apps.json"))
    server_module.agent_factory = AgentFactory(
        model_base_url="http://test:8080/v1",
        model_api_key="test-key",
    )
    server_module.session_manager = SessionManager(db_path=str(tmp_path / "sessions.db"))
    
    with TestClient(app) as c:
        yield c


class TestHealthCheck:
    def test_health_check(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "deepagent"


class TestApplicationAPIs:
    def test_create_app(self, client):
        response = client.post(
            "/v1/apps",
            json={
                "name": "Test App",
                "description": "A test application",
                "model": "gpt-4",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test App"
        assert data["description"] == "A test application"
        assert data["model"] == "gpt-4"
        assert data["status"] == "created"
        assert "app_id" in data

    def test_list_apps(self, client):
        # Create two apps
        client.post("/v1/apps", json={"name": "App 1"})
        client.post("/v1/apps", json={"name": "App 2"})

        response = client.get("/v1/apps")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 2
        assert len(data["apps"]) >= 2

    def test_get_app(self, client):
        # Create app
        create_response = client.post("/v1/apps", json={"name": "Get Me"})
        app_id = create_response.json()["app_id"]

        # Get app
        response = client.get(f"/v1/apps/{app_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["app_id"] == app_id
        assert data["name"] == "Get Me"

    def test_get_app_not_found(self, client):
        response = client.get("/v1/apps/app_nonexistent")
        assert response.status_code == 404

    def test_update_app(self, client):
        # Create app
        create_response = client.post("/v1/apps", json={"name": "Old Name"})
        app_id = create_response.json()["app_id"]

        # Update app
        response = client.put(
            f"/v1/apps/{app_id}",
            json={"name": "New Name", "description": "Updated"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "New Name"
        assert data["description"] == "Updated"

    def test_update_app_not_found(self, client):
        response = client.put(
            "/v1/apps/app_nonexistent",
            json={"name": "X"},
        )
        assert response.status_code == 404

    def test_delete_app(self, client):
        # Create app
        create_response = client.post("/v1/apps", json={"name": "Delete Me"})
        app_id = create_response.json()["app_id"]

        # Delete app
        response = client.delete(f"/v1/apps/{app_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "deleted"
        assert data["app_id"] == app_id

        # Verify deleted
        get_response = client.get(f"/v1/apps/{app_id}")
        assert get_response.status_code == 404

    def test_delete_app_not_found(self, client):
        response = client.delete("/v1/apps/app_nonexistent")
        assert response.status_code == 404

    def test_activate_app(self, client):
        # Create app
        create_response = client.post("/v1/apps", json={"name": "Activate Me"})
        app_id = create_response.json()["app_id"]

        # Activate app
        response = client.post(f"/v1/apps/{app_id}/activate")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "active"

    def test_activate_app_not_found(self, client):
        response = client.post("/v1/apps/app_nonexistent/activate")
        assert response.status_code == 404

    def test_deactivate_app(self, client):
        # Create and activate app
        create_response = client.post("/v1/apps", json={"name": "Deactivate Me"})
        app_id = create_response.json()["app_id"]
        client.post(f"/v1/apps/{app_id}/activate")

        # Deactivate app
        response = client.post(f"/v1/apps/{app_id}/deactivate")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "inactive"

    def test_deactivate_app_not_found(self, client):
        response = client.post("/v1/apps/app_nonexistent/deactivate")
        assert response.status_code == 404


class TestSessionAPIs:
    def test_create_session(self, client):
        response = client.post(
            "/v1/sessions",
            json={
                "app_id": "app_test",
                "user_id": "user_123",
                "title": "Test Session",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["app_id"] == "app_test"
        assert data["user_id"] == "user_123"
        assert data["title"] == "Test Session"
        assert data["status"] == "active"
        assert "session_id" in data

    def test_list_sessions(self, client):
        # Create sessions
        client.post("/v1/sessions", json={"app_id": "app_1"})
        client.post("/v1/sessions", json={"app_id": "app_2"})

        response = client.get("/v1/sessions")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 2
        assert len(data["sessions"]) >= 2

    def test_list_sessions_filter_by_app(self, client):
        client.post("/v1/sessions", json={"app_id": "app_filter"})
        client.post("/v1/sessions", json={"app_id": "app_other"})

        response = client.get("/v1/sessions?app_id=app_filter")
        assert response.status_code == 200
        data = response.json()
        for session in data["sessions"]:
            assert session["app_id"] == "app_filter"

    def test_get_session(self, client):
        # Create session
        create_response = client.post(
            "/v1/sessions",
            json={"app_id": "app_test", "title": "Get Me"},
        )
        session_id = create_response.json()["session_id"]

        # Get session
        response = client.get(f"/v1/sessions/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        assert data["title"] == "Get Me"

    def test_get_session_not_found(self, client):
        response = client.get("/v1/sessions/sess_nonexistent")
        assert response.status_code == 404

    def test_delete_session(self, client):
        # Create session
        create_response = client.post("/v1/sessions", json={"app_id": "app_test"})
        session_id = create_response.json()["session_id"]

        # Delete session
        response = client.delete(f"/v1/sessions/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "deleted"
        assert data["session_id"] == session_id

        # Verify deleted
        get_response = client.get(f"/v1/sessions/{session_id}")
        assert get_response.status_code == 404

    def test_delete_session_not_found(self, client):
        response = client.delete("/v1/sessions/sess_nonexistent")
        assert response.status_code == 404

    def test_archive_session(self, client):
        # Create session
        create_response = client.post("/v1/sessions", json={"app_id": "app_test"})
        session_id = create_response.json()["session_id"]

        # Archive session
        response = client.post(f"/v1/sessions/{session_id}/archive")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "archived"

    def test_archive_session_not_found(self, client):
        response = client.post("/v1/sessions/sess_nonexistent/archive")
        assert response.status_code == 404

    def test_get_session_messages(self, client):
        # Create session
        create_response = client.post("/v1/sessions", json={"app_id": "app_test"})
        session_id = create_response.json()["session_id"]

        # Get messages (empty initially)
        response = client.get(f"/v1/sessions/{session_id}/messages")
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        assert data["total"] == 0
        assert data["messages"] == []

    def test_get_session_messages_not_found(self, client):
        response = client.get("/v1/sessions/sess_nonexistent/messages")
        assert response.status_code == 404


class TestChatCompletionsAPI:
    def test_chat_completions_basic(self, client):
        # This test requires AI Gateway to be running
        # Skip if gateway is not available
        pytest.skip("Requires AI Gateway connection")

    def test_chat_completions_with_session(self, client):
        # This test requires AI Gateway to be running
        pytest.skip("Requires AI Gateway connection")

    def test_chat_completions_streaming(self, client):
        # This test requires AI Gateway to be running
        pytest.skip("Requires AI Gateway connection")


class TestMCPAPI:
    def test_mcp_list_tools(self, client):
        # This test requires MCP Gateway to be running
        pytest.skip("Requires MCP Gateway connection")

    def test_mcp_call_tool(self, client):
        # This test requires MCP Gateway to be running
        pytest.skip("Requires MCP Gateway connection")
