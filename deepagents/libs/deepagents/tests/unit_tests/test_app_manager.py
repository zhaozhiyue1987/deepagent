"""Unit tests for AppManager."""

import json
import os
import tempfile

import pytest

from deepagents.app_manager import AppManager


@pytest.fixture
def temp_storage(tmp_path):
    """Create temporary storage path."""
    return str(tmp_path / "apps.json")


@pytest.fixture
def app_manager(temp_storage):
    """Create AppManager with temp storage."""
    return AppManager(storage_path=temp_storage)


class TestCreateApp:
    def test_create_app_basic(self, app_manager):
        app = app_manager.create_app(name="Test App")
        assert app.app_id.startswith("app_")
        assert app.name == "Test App"
        assert app.status == "created"
        assert app.model == "max01"

    def test_create_app_with_all_params(self, app_manager):
        app = app_manager.create_app(
            name="Full App",
            description="A full test app",
            system_prompt="You are a test assistant.",
            model="gpt-4",
            tools=["tool_a", "tool_b"],
            subagents=[{"name": "sub1", "description": "sub agent", "system_prompt": "do stuff"}],
            skills=["/skills/test.md"],
            memory_enabled=True,
            max_turns=100,
            temperature=0.5,
            timeout=60,
            metadata={"env": "test"},
        )
        assert app.name == "Full App"
        assert app.description == "A full test app"
        assert app.system_prompt == "You are a test assistant."
        assert app.model == "gpt-4"
        assert app.tools == ["tool_a", "tool_b"]
        assert len(app.subagents) == 1
        assert app.subagents[0].name == "sub1"
        assert app.skills == ["/skills/test.md"]
        assert app.memory_enabled is True
        assert app.max_turns == 100
        assert app.temperature == 0.5
        assert app.timeout == 60
        assert app.metadata == {"env": "test"}

    def test_create_app_persists_to_file(self, app_manager, temp_storage):
        app = app_manager.create_app(name="Persisted App")
        assert os.path.exists(temp_storage)
        with open(temp_storage) as f:
            data = json.load(f)
        assert len(data) == 1
        assert data[0]["name"] == "Persisted App"

    def test_create_multiple_apps(self, app_manager):
        app1 = app_manager.create_app(name="App 1")
        app2 = app_manager.create_app(name="App 2")
        assert app1.app_id != app2.app_id
        assert len(app_manager.apps) == 2


class TestGetApp:
    def test_get_existing_app(self, app_manager):
        created = app_manager.create_app(name="Get Me")
        retrieved = app_manager.get_app(created.app_id)
        assert retrieved is not None
        assert retrieved.app_id == created.app_id
        assert retrieved.name == "Get Me"

    def test_get_nonexistent_app(self, app_manager):
        assert app_manager.get_app("app_nonexistent") is None


class TestListApps:
    def test_list_all_apps(self, app_manager):
        app_manager.create_app(name="App 1")
        app_manager.create_app(name="App 2")
        apps = app_manager.list_apps()
        assert len(apps) == 2

    def test_list_apps_with_status_filter(self, app_manager):
        app1 = app_manager.create_app(name="Active App")
        app_manager.create_app(name="Created App")
        app_manager.activate_app(app1.app_id)

        active = app_manager.list_apps(status="active")
        assert len(active) == 1
        assert active[0].name == "Active App"

        created = app_manager.list_apps(status="created")
        assert len(created) == 1
        assert created[0].name == "Created App"

    def test_list_apps_with_pagination(self, app_manager):
        for i in range(5):
            app_manager.create_app(name=f"App {i}")
        apps = app_manager.list_apps(limit=2, offset=0)
        assert len(apps) == 2
        apps = app_manager.list_apps(limit=2, offset=4)
        assert len(apps) == 1


class TestUpdateApp:
    def test_update_app_name(self, app_manager):
        app = app_manager.create_app(name="Old Name")
        updated = app_manager.update_app(app.app_id, name="New Name")
        assert updated.name == "New Name"

    def test_update_nonexistent_app(self, app_manager):
        result = app_manager.update_app("app_nonexistent", name="X")
        assert result is None

    def test_update_preserves_app_id(self, app_manager):
        app = app_manager.create_app(name="Test")
        updated = app_manager.update_app(app.app_id, description="new desc")
        assert updated.app_id == app.app_id


class TestDeleteApp:
    def test_delete_existing_app(self, app_manager):
        app = app_manager.create_app(name="Delete Me")
        assert app_manager.delete_app(app.app_id) is True
        assert app_manager.get_app(app.app_id) is None

    def test_delete_nonexistent_app(self, app_manager):
        assert app_manager.delete_app("app_nonexistent") is False


class TestActivateDeactivate:
    def test_activate_app(self, app_manager):
        app = app_manager.create_app(name="Activate Me")
        assert app.status == "created"
        activated = app_manager.activate_app(app.app_id)
        assert activated.status == "active"

    def test_deactivate_app(self, app_manager):
        app = app_manager.create_app(name="Deactivate Me")
        app_manager.activate_app(app.app_id)
        deactivated = app_manager.deactivate_app(app.app_id)
        assert deactivated.status == "inactive"

    def test_activate_nonexistent(self, app_manager):
        assert app_manager.activate_app("app_x") is None

    def test_deactivate_nonexistent(self, app_manager):
        assert app_manager.deactivate_app("app_x") is None


class TestPersistence:
    def test_reload_from_file(self, temp_storage):
        mgr1 = AppManager(storage_path=temp_storage)
        mgr1.create_app(name="Persistent App")

        mgr2 = AppManager(storage_path=temp_storage)
        apps = mgr2.list_apps()
        assert len(apps) == 1
        assert apps[0].name == "Persistent App"
