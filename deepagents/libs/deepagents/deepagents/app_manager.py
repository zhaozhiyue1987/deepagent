"""Application manager for DeepAgent.

This module provides application lifecycle management,
including creation, activation, and configuration persistence.
"""

import json
import os
import uuid
from datetime import datetime
from typing import Optional

from .models import AppConfig, SubAgentConfig


class AppManager:
    """Manages application configurations and lifecycle."""

    def __init__(self, storage_path: str = "data/apps.json"):
        """Initialize app manager.

        Args:
            storage_path: Path to store application configurations
        """
        self.storage_path = storage_path
        self.apps: dict[str, AppConfig] = {}
        self._load_apps()

    def _load_apps(self) -> None:
        """Load applications from storage."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for app_data in data:
                        app = AppConfig(**app_data)
                        self.apps[app.app_id] = app
            except Exception as e:
                print(f"Warning: Failed to load apps from {self.storage_path}: {e}")

    def _save_apps(self) -> None:
        """Save applications to storage."""
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(
                [app.model_dump(mode="json") for app in self.apps.values()],
                f,
                indent=2,
                ensure_ascii=False,
            )

    def create_app(
        self,
        name: str,
        description: str = "",
        system_prompt: str = "You are a helpful AI assistant.",
        model: str = "max01",
        tools: list[str] = None,
        subagents: list[dict] = None,
        skills: list[str] = None,
        mcp_servers: list[str] = None,
        memory_enabled: bool = False,
        max_turns: int = 50,
        temperature: float = 0.7,
        timeout: int = 120,
        metadata: dict = None,
    ) -> AppConfig:
        """Create a new application.

        Args:
            name: Application name
            description: Application description
            system_prompt: System prompt for the agent
            model: Model name
            tools: List of enabled tools
            subagents: List of subagent configurations
            skills: List of skill file paths or skill ids
        mcp_servers: List of bound MCP server ids
        memory_enabled: Enable memory
            max_turns: Maximum conversation turns
            temperature: Model temperature
            timeout: Timeout in seconds
            metadata: Extension metadata

        Returns:
            Created application configuration
        """
        app_id = f"app_{uuid.uuid4().hex[:8]}"

        # Convert subagent dicts to SubAgentConfig
        subagent_configs = []
        if subagents:
            for sa in subagents:
                subagent_configs.append(SubAgentConfig(**sa))

        app = AppConfig(
            app_id=app_id,
            name=name,
            description=description,
            system_prompt=system_prompt,
            model=model,
            tools=tools or [],
            subagents=subagent_configs,
            skills=skills or [],
            mcp_servers=mcp_servers or [],
            memory_enabled=memory_enabled,
            max_turns=max_turns,
            temperature=temperature,
            timeout=timeout,
            status="created",
            metadata=metadata or {},
        )

        self.apps[app_id] = app
        self._save_apps()

        return app

    def get_app(self, app_id: str) -> Optional[AppConfig]:
        """Get application by ID.

        Args:
            app_id: Application ID

        Returns:
            Application configuration or None
        """
        return self.apps.get(app_id)

    def list_apps(
        self,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[AppConfig]:
        """List applications with optional filtering.

        Args:
            status: Filter by status
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of application configurations
        """
        apps = list(self.apps.values())

        if status:
            apps = [app for app in apps if app.status == status]

        return apps[offset : offset + limit]

    def update_app(self, app_id: str, **kwargs) -> Optional[AppConfig]:
        """Update application configuration.

        Args:
            app_id: Application ID
            **kwargs: Fields to update

        Returns:
            Updated application or None if not found
        """
        app = self.apps.get(app_id)
        if not app:
            return None

        # Update fields
        for key, value in kwargs.items():
            if hasattr(app, key) and key not in ["app_id", "created_at"]:
                setattr(app, key, value)

        app.updated_at = datetime.now()
        self._save_apps()

        return app

    def delete_app(self, app_id: str) -> bool:
        """Delete application.

        Args:
            app_id: Application ID

        Returns:
            True if deleted, False if not found
        """
        if app_id in self.apps:
            del self.apps[app_id]
            self._save_apps()
            return True
        return False

    def activate_app(self, app_id: str) -> Optional[AppConfig]:
        """Activate application.

        Args:
            app_id: Application ID

        Returns:
            Activated application or None if not found
        """
        app = self.apps.get(app_id)
        if not app:
            return None

        app.status = "active"
        app.updated_at = datetime.now()
        self._save_apps()

        return app

    def deactivate_app(self, app_id: str) -> Optional[AppConfig]:
        """Deactivate application.

        Args:
            app_id: Application ID

        Returns:
            Deactivated application or None if not found
        """
        app = self.apps.get(app_id)
        if not app:
            return None

        app.status = "inactive"
        app.updated_at = datetime.now()
        self._save_apps()

        return app
