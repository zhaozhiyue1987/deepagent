"""Unit tests for SessionManager."""

import pytest

from deepagents.session_manager import SessionManager


@pytest.fixture
def session_manager(tmp_path):
    """Create SessionManager with temp database."""
    return SessionManager(db_path=str(tmp_path / "sessions.db"))


class TestCreateSession:
    def test_create_session_basic(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        assert session.session_id.startswith("sess_")
        assert session.app_id == "app_test"
        assert session.status == "active"
        assert session.message_count == 0

    def test_create_session_with_all_params(self, session_manager):
        session = session_manager.create_session(
            app_id="app_123",
            user_id="user_456",
            title="Test Session",
            metadata={"env": "test"},
        )
        assert session.app_id == "app_123"
        assert session.user_id == "user_456"
        assert session.title == "Test Session"
        assert session.metadata == {"env": "test"}


class TestGetSession:
    def test_get_existing_session(self, session_manager):
        created = session_manager.create_session(app_id="app_test")
        retrieved = session_manager.get_session(created.session_id)
        assert retrieved is not None
        assert retrieved.session_id == created.session_id

    def test_get_nonexistent_session(self, session_manager):
        assert session_manager.get_session("sess_nonexistent") is None


class TestListSessions:
    def test_list_all_sessions(self, session_manager):
        session_manager.create_session(app_id="app_1")
        session_manager.create_session(app_id="app_2")
        sessions = session_manager.list_sessions()
        assert len(sessions) == 2

    def test_list_sessions_filter_by_app(self, session_manager):
        session_manager.create_session(app_id="app_1")
        session_manager.create_session(app_id="app_2")
        session_manager.create_session(app_id="app_1")

        sessions = session_manager.list_sessions(app_id="app_1")
        assert len(sessions) == 2

    def test_list_sessions_filter_by_user(self, session_manager):
        session_manager.create_session(app_id="app_1", user_id="user_a")
        session_manager.create_session(app_id="app_1", user_id="user_b")

        sessions = session_manager.list_sessions(user_id="user_a")
        assert len(sessions) == 1

    def test_list_sessions_filter_by_status(self, session_manager):
        s1 = session_manager.create_session(app_id="app_1")
        session_manager.create_session(app_id="app_1")
        session_manager.archive_session(s1.session_id)

        active = session_manager.list_sessions(status="active")
        assert len(active) == 1
        archived = session_manager.list_sessions(status="archived")
        assert len(archived) == 1

    def test_list_sessions_pagination(self, session_manager):
        for i in range(5):
            session_manager.create_session(app_id=f"app_{i}")
        sessions = session_manager.list_sessions(limit=2, offset=0)
        assert len(sessions) == 2


class TestDeleteSession:
    def test_delete_existing_session(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        assert session_manager.delete_session(session.session_id) is True
        assert session_manager.get_session(session.session_id) is None

    def test_delete_nonexistent_session(self, session_manager):
        assert session_manager.delete_session("sess_nonexistent") is False


class TestArchiveSession:
    def test_archive_session(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        archived = session_manager.archive_session(session.session_id)
        assert archived.status == "archived"

    def test_archive_nonexistent(self, session_manager):
        assert session_manager.archive_session("sess_x") is None


class TestAddMessage:
    def test_add_user_message(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        msg = session_manager.add_message(
            session_id=session.session_id,
            role="user",
            content="Hello",
        )
        assert msg.role == "user"
        assert msg.content == "Hello"

    def test_add_message_increments_count(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        session_manager.add_message(session.session_id, "user", "msg1")
        session_manager.add_message(session.session_id, "assistant", "reply1")

        updated = session_manager.get_session(session.session_id)
        assert updated.message_count == 2

    def test_add_message_with_tool_calls(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        msg = session_manager.add_message(
            session_id=session.session_id,
            role="assistant",
            content="",
            tool_calls=[{"name": "search", "args": {"q": "test"}}],
        )
        assert len(msg.tool_calls) == 1


class TestGetMessages:
    def test_get_messages(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        session_manager.add_message(session.session_id, "user", "Hello")
        session_manager.add_message(session.session_id, "assistant", "Hi there")

        messages = session_manager.get_messages(session.session_id)
        assert len(messages) == 2
        assert messages[0].role == "user"
        assert messages[1].role == "assistant"

    def test_get_messages_order_desc(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        session_manager.add_message(session.session_id, "user", "First")
        session_manager.add_message(session.session_id, "user", "Second")

        messages = session_manager.get_messages(session.session_id, order="desc")
        assert messages[0].content == "Second"

    def test_get_messages_with_limit(self, session_manager):
        session = session_manager.create_session(app_id="app_test")
        for i in range(5):
            session_manager.add_message(session.session_id, "user", f"msg{i}")

        messages = session_manager.get_messages(session.session_id, limit=2)
        assert len(messages) == 2
