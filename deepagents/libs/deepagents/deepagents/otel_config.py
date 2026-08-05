"""OpenTelemetry configuration and instrumentation for DeepAgent.

This module provides OpenTelemetry integration for tracing agent execution,
model calls, and MCP tool invocations according to the AI Gateway contract.
"""

import os
from contextlib import contextmanager
from typing import Any, Optional

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator


class DeepAgentTracer:
    """Manages OpenTelemetry tracing for DeepAgent execution."""

    def __init__(
        self,
        service_name: str = "deepagent",
        otlp_endpoint: Optional[str] = None,
        sampling_rate: float = 1.0,
    ):
        """Initialize tracer.

        Args:
            service_name: Service name for tracing
            otlp_endpoint: OTLP exporter endpoint (defaults to env var)
            sampling_rate: Trace sampling rate (0.0 to 1.0)
        """
        self.service_name = service_name
        self.otlp_endpoint = otlp_endpoint or os.getenv(
            "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"
        )
        self.sampling_rate = sampling_rate

        # Initialize tracer provider
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)

        # Add OTLP exporter
        exporter = OTLPSpanExporter(endpoint=self.otlp_endpoint, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(exporter))

        trace.set_tracer_provider(provider)
        self.tracer = trace.get_tracer(__name__)
        self.propagator = TraceContextTextMapPropagator()

    @contextmanager
    def agent_run_span(
        self,
        run_id: str,
        platform: str = "deepagent",
        application_id: str = "",
        agent_id: str = "",
        tenant_id: str = "",
        parent_context: Optional[trace.Context] = None,
    ):
        """Create agent.run span for tracking complete agent execution.

        Args:
            run_id: Unique identifier for this agent run
            platform: Platform identifier
            application_id: Application identifier
            agent_id: Agent identifier
            tenant_id: Tenant identifier
            parent_context: Parent trace context for propagation

        Yields:
            Span object for agent.run
        """
        attributes = {
            "agent.platform": platform,
            "agent.application_id": application_id,
            "agent.id": agent_id,
            "agent.run_id": run_id,
            "tenant.id": tenant_id,
        }

        with self.tracer.start_as_current_span(
            "agent.run",
            attributes=attributes,
            context=parent_context,
        ) as span:
            yield span

    @contextmanager
    def gen_ai_chat_span(
        self,
        model: str,
        provider: str = "",
        route_id: str = "",
        parent_context: Optional[trace.Context] = None,
    ):
        """Create gen_ai.chat span for model invocations.

        Args:
            model: Model name
            provider: Provider name
            route_id: Gateway route identifier
            parent_context: Parent trace context

        Yields:
            Span object for gen_ai.chat
        """
        attributes = {
            "gen_ai.request.model": model,
            "provider.name": provider,
            "higress.route_id": route_id,
        }

        with self.tracer.start_as_current_span(
            "gen_ai.chat",
            attributes=attributes,
            context=parent_context,
        ) as span:
            yield span

    @contextmanager
    def mcp_tools_list_span(
        self,
        service_id: str,
        protocol: str = "mcp",
        catalog_version: str = "",
        parent_context: Optional[trace.Context] = None,
    ):
        """Create mcp.tools.list span for tool discovery.

        Args:
            service_id: MCP service identifier
            protocol: Protocol version
            catalog_version: Catalog version
            parent_context: Parent trace context

        Yields:
            Span object for mcp.tools.list
        """
        attributes = {
            "mcp.service_id": service_id,
            "mcp.protocol": protocol,
            "mcp.catalog_version": catalog_version,
        }

        with self.tracer.start_as_current_span(
            "mcp.tools.list",
            attributes=attributes,
            context=parent_context,
        ) as span:
            yield span

    @contextmanager
    def mcp_tools_call_span(
        self,
        service_id: str,
        tool_name: str,
        tool_call_id: str = "",
        policy_decision: str = "",
        parent_context: Optional[trace.Context] = None,
    ):
        """Create mcp.tools.call span for tool invocations.

        Args:
            service_id: MCP service identifier
            tool_name: Tool name
            tool_call_id: Unique tool call identifier
            policy_decision: Gateway policy decision
            parent_context: Parent trace context

        Yields:
            Span object for mcp.tools.call
        """
        attributes = {
            "mcp.service_id": service_id,
            "mcp.tool_name": tool_name,
            "tool_call_id": tool_call_id,
            "policy.decision": policy_decision,
        }

        with self.tracer.start_as_current_span(
            "mcp.tools.call",
            attributes=attributes,
            context=parent_context,
        ) as span:
            yield span

    def extract_context(self, carrier: dict[str, str]) -> trace.Context:
        """Extract trace context from carrier (e.g., HTTP headers).

        Args:
            carrier: Dictionary containing trace context headers

        Returns:
            Extracted trace context
        """
        return self.propagator.extract(carrier)

    def inject_context(self, carrier: dict[str, str]) -> None:
        """Inject current trace context into carrier.

        Args:
            carrier: Dictionary to inject trace context into
        """
        self.propagator.inject(carrier)


# Global tracer instance
_tracer: Optional[DeepAgentTracer] = None


def get_tracer() -> DeepAgentTracer:
    """Get or create global tracer instance."""
    global _tracer
    if _tracer is None:
        _tracer = DeepAgentTracer()
    return _tracer


def init_tracer(
    service_name: str = "deepagent",
    otlp_endpoint: Optional[str] = None,
    sampling_rate: float = 1.0,
) -> DeepAgentTracer:
    """Initialize global tracer with custom configuration.

    Args:
        service_name: Service name for tracing
        otlp_endpoint: OTLP exporter endpoint
        sampling_rate: Trace sampling rate

    Returns:
        Configured tracer instance
    """
    global _tracer
    _tracer = DeepAgentTracer(service_name, otlp_endpoint, sampling_rate)
    return _tracer
