"""Session manager for DeepAgent.

This module provides session lifecycle management,
including creation, history tracking, and message persistence.
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Optional

from .models import Message, Session


class SessionManager:
    """Manages session lifecycle and message history."""

    def __init__(self, db_path: str = "data/sessions.db"):
        """Initialize session manager.

        Args:
            db_path: Path to SQLite database
        """
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    app_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    status TEXT DEFAULT 'active',
                    message_count INTEGER DEFAULT 0,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT,
                    tool_calls TEXT,
                    tool_call_id TEXT,
                    token_count INTEGER DEFAULT 0,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_user 
                ON sessions(user_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_app 
                ON sessions(app_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session 
                ON messages(session_id)
            """)

    def create_session(
        self,
        app_id: str,
        user_id: str = "",
        title: str = "",
        metadata: dict = None,
    ) -> Session:
        """Create a new session.

        Args:
            app_id: Application ID
            user_id: User identifier
            title: Session title
            metadata: Extension metadata

        Returns:
            Created session
        """
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        now = datetime.now()

        session = Session(
            session_id=session_id,
            app_id=app_id,
            user_id=user_id,
            title=title,
            status="active",
            created_at=now,
            updated_at=now,
            message_count=0,
            metadata=metadata or {},
        )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO sessions 
                (session_id, app_id, user_id, title, status, message_count, metadata, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.session_id,
                    session.app_id,
                    session.user_id,
                    session.title,
                    session.status,
                    session.message_count,
                    json.dumps(session.metadata),
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                ),
            )

        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        """Get session by ID.

        Args:
            session_id: Session ID

        Returns:
            Session or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            row = cursor.fetchone()

            if not row:
                return None

            return Session(
                session_id=row["session_id"],
                app_id=row["app_id"],
                user_id=row["user_id"],
                title=row["title"],
                status=row["status"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
                message_count=row["message_count"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else {},
            )

    def list_sessions(
        self,
        user_id: Optional[str] = None,
        app_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Session]:
        """List sessions with optional filtering.

        Args:
            user_id: Filter by user ID
            app_id: Filter by app ID
            status: Filter by status
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of sessions
        """
        query = "SELECT * FROM sessions WHERE 1=1"
        params = []

        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)

        if app_id:
            query += " AND app_id = ?"
            params.append(app_id)

        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY updated_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()

            sessions = []
            for row in rows:
                sessions.append(
                    Session(
                        session_id=row["session_id"],
                        app_id=row["app_id"],
                        user_id=row["user_id"],
                        title=row["title"],
                        status=row["status"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        updated_at=datetime.fromisoformat(row["updated_at"]),
                        message_count=row["message_count"],
                        metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    )
                )

            return sessions

    def delete_session(self, session_id: str) -> bool:
        """Delete session.

        Args:
            session_id: Session ID

        Returns:
            True if deleted, False if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            # Delete messages first
            conn.execute(
                "DELETE FROM messages WHERE session_id = ?",
                (session_id,),
            )
            # Delete session
            cursor = conn.execute(
                "DELETE FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    def archive_session(self, session_id: str) -> Optional[Session]:
        """Archive session.

        Args:
            session_id: Session ID

        Returns:
            Archived session or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE sessions 
                SET status = 'archived', updated_at = ?
                WHERE session_id = ?
                """,
                (datetime.now().isoformat(), session_id),
            )

            if cursor.rowcount == 0:
                return None

        # Get session after transaction is committed
        return self.get_session(session_id)

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_calls: list[dict] = None,
        tool_call_id: str = "",
        token_count: int = 0,
    ) -> Message:
        """Add message to session.

        Args:
            session_id: Session ID
            role: Message role (user/assistant/system/tool)
            content: Message content
            tool_calls: Tool calls (for assistant messages)
            tool_call_id: Tool call ID (for tool messages)
            token_count: Token consumption

        Returns:
            Created message
        """
        now = datetime.now()

        message = Message(
            role=role,
            content=content,
            tool_calls=tool_calls or [],
            tool_call_id=tool_call_id,
            timestamp=now,
            token_count=token_count,
        )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO messages 
                (session_id, role, content, tool_calls, tool_call_id, token_count, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    message.role,
                    message.content,
                    json.dumps(message.tool_calls),
                    message.tool_call_id,
                    message.token_count,
                    message.timestamp.isoformat(),
                ),
            )

            # Update session message count and timestamp
            conn.execute(
                """
                UPDATE sessions 
                SET message_count = message_count + 1, updated_at = ?
                WHERE session_id = ?
                """,
                (now.isoformat(), session_id),
            )

        return message

    def get_messages(
        self,
        session_id: str,
        limit: int = 50,
        order: str = "asc",
    ) -> list[Message]:
        """Get messages for a session.

        Args:
            session_id: Session ID
            limit: Maximum number of messages
            order: Sort order (asc/desc)

        Returns:
            List of messages
        """
        query = f"""
            SELECT * FROM messages 
            WHERE session_id = ?
            ORDER BY timestamp {order.upper()}
            LIMIT ?
        """

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(query, (session_id, limit))
            rows = cursor.fetchall()

            messages = []
            for row in rows:
                messages.append(
                    Message(
                        role=row["role"],
                        content=row["content"],
                        tool_calls=json.loads(row["tool_calls"]) if row["tool_calls"] else [],
                        tool_call_id=row["tool_call_id"],
                        timestamp=datetime.fromisoformat(row["timestamp"]),
                        token_count=row["token_count"],
                    )
                )

            return messages
