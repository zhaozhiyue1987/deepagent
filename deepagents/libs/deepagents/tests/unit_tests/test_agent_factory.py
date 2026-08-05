"""Unit tests for AgentFactory."""

import pytest
from unittest.mock import MagicMock, patch

from deepagents.agent_factory import AgentFactory
from deepagents.models import AppConfig


@pytest.fixture
def agent_factory():
    """Create AgentFactory with mock dependencies."""
    return AgentFactory(
        model_base_url="http://test:8080/v1",
        model_api_key="test-key",
    )


@pytest.fixture
def sample_app_config():
    """Create sample AppConfig for testing."""
    return AppConfig(
        app_id="app_test",
        name="Test App",
        description="Test application",
        system_prompt="You are a test assistant.",
        model="gpt-4",
        temperature=0.7,
        timeout=120,
    )


class TestCreateModel:
    def test_create_model_basic(self, agent_factory, sample_app_config):
        model = agent_factory._create_model(sample_app_config)
        assert model is not None
        assert model.model_name == "gpt-4"
        assert model.temperature == 0.7

    def test_create_model_custom_temperature(self, agent_factory):
        config = AppConfig(
            app_id="app_temp",
            name="Temp App",
            model="gpt-4",
            temperature=0.3,
        )
        model = agent_factory._create_model(config)
        assert model.temperature == 0.3


class TestBuildSubagents:
    def test_build_subagents_empty(self, agent_factory, sample_app_config):
        subagents = agent_factory._build_subagents(sample_app_config)
        assert subagents == []

    @patch("deepagents.middleware.subagents.SubAgent")
    def test_build_subagents_with_config(self, mock_subagent_class, agent_factory):
        from deepagents.models import SubAgentConfig

        config = AppConfig(
            app_id="app_sub",
            name="Sub App",
            model="gpt-4",
            subagents=[
                SubAgentConfig(
                    name="helper",
                    description="Helper agent",
                    system_prompt="Help the user.",
                )
            ],
        )

        mock_subagent = MagicMock()
        mock_subagent_class.return_value = mock_subagent

        subagents = agent_factory._build_subagents(config)
        assert len(subagents) == 1
        mock_subagent_class.assert_called_once_with(
            name="helper",
            description="Helper agent",
            system_prompt="Help the user.",
        )


class TestCreateAgent:
    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_basic(self, mock_create, agent_factory, sample_app_config):
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent = agent_factory.create_agent(sample_app_config)
        assert agent == mock_agent
        mock_create.assert_called_once()

    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_caches_result(self, mock_create, agent_factory, sample_app_config):
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent1 = agent_factory.create_agent(sample_app_config)
        agent2 = agent_factory.create_agent(sample_app_config)

        assert agent1 == agent2
        assert mock_create.call_count == 1

    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_force_recreate(self, mock_create, agent_factory, sample_app_config):
        mock_agent1 = MagicMock()
        mock_agent2 = MagicMock()
        mock_create.side_effect = [mock_agent1, mock_agent2]

        agent1 = agent_factory.create_agent(sample_app_config)
        agent2 = agent_factory.create_agent(sample_app_config, force_recreate=True)

        assert agent1 != agent2
        assert mock_create.call_count == 2

    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_with_skills(self, mock_create, agent_factory):
        config = AppConfig(
            app_id="app_skills",
            name="Skills App",
            model="gpt-4",
            skills=["/skills/test.md"],
        )
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent_factory.create_agent(config)

        call_kwargs = mock_create.call_args[1]
        assert "skills" in call_kwargs
        assert call_kwargs["skills"] == ["/skills/test.md"]

    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_with_memory(self, mock_create, agent_factory):
        config = AppConfig(
            app_id="app_memory",
            name="Memory App",
            model="gpt-4",
            memory_enabled=True,
        )
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent_factory.create_agent(config)

        call_kwargs = mock_create.call_args[1]
        assert "memory" in call_kwargs
        assert call_kwargs["memory"] == ["/memory/default.md"]

    @patch("deepagents.graph.create_deep_agent")
    def test_create_agent_with_checkpointer(self, mock_create):
        factory = AgentFactory(
            model_base_url="http://test:8080/v1",
            model_api_key="test-key",
            checkpointer=MagicMock(),
        )
        config = AppConfig(
            app_id="app_ckpt",
            name="Checkpoint App",
            model="gpt-4",
        )
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        factory.create_agent(config)

        call_kwargs = mock_create.call_args[1]
        assert "checkpointer" in call_kwargs


class TestCacheManagement:
    @patch("deepagents.graph.create_deep_agent")
    def test_invalidate_cache(self, mock_create, agent_factory, sample_app_config):
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent_factory.create_agent(sample_app_config)
        assert sample_app_config.app_id in agent_factory._agent_cache

        agent_factory.invalidate_cache(sample_app_config.app_id)
        assert sample_app_config.app_id not in agent_factory._agent_cache

    @patch("deepagents.graph.create_deep_agent")
    def test_clear_cache(self, mock_create, agent_factory):
        config1 = AppConfig(app_id="app_1", name="App 1", model="gpt-4")
        config2 = AppConfig(app_id="app_2", name="App 2", model="gpt-4")
        mock_agent = MagicMock()
        mock_create.return_value = mock_agent

        agent_factory.create_agent(config1)
        agent_factory.create_agent(config2)
        assert len(agent_factory._agent_cache) == 2

        agent_factory.clear_cache()
        assert len(agent_factory._agent_cache) == 0
