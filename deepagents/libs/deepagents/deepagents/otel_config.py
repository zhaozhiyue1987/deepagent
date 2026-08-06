"""OpenTelemetry configuration and instrumentation for DeepAgent.

This module provides OpenTelemetry integration for tracing agent execution,
model calls, and MCP tool invocations according to the AI Gateway contract.
"""

import contextvars
import logging
import os
from contextlib import contextmanager
from typing import Any, Optional

import httpx
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter as OTLPGrpcSpanExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter as OTLPHttpSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

logger = logging.getLogger("deepagent.trace")


# ---------------------------------------------------------------------------
# Business context variables for propagating agent identity to outbound calls
# ---------------------------------------------------------------------------

_agent_run_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "agent_run_id", default=""
)
_agent_platform_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "agent_platform", default=""
)
_agent_app_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "agent_app_id", default=""
)


def _bypass_proxy_for_endpoint(endpoint: str) -> None:
    """Add the OTLP endpoint host to NO_PROXY so spans bypass system proxy.

    grpcio and requests both honor HTTP_PROXY/HTTPS_PROXY env vars. When the
    collector runs on localhost, the system proxy would intercept the export
    request and silently drop the spans. This function extracts the host from
    the endpoint and appends it to both NO_PROXY and no_proxy.
    """
    from urllib.parse import urlparse

    parsed = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
    host = parsed.hostname or "127.0.0.1"
    for var in ("NO_PROXY", "no_proxy"):
        current = os.environ.get(var, "")
        if host not in current.split(","):
            os.environ[var] = f"{current},{host}" if current else host


def set_business_context(
    run_id: str = "",
    platform: str = "",
    app_id: str = "",
) -> None:
    """Set business identity context variables.

    These are read by httpx event hooks to inject X-Agent-* headers
    into outbound requests to the AI gateway.
    """
    if run_id:
        _agent_run_id_var.set(run_id)
    if platform:
        _agent_platform_var.set(platform)
    if app_id:
        _agent_app_id_var.set(app_id)


def get_business_headers() -> dict[str, str]:
    """Return business identity headers for outbound requests."""
    headers: dict[str, str] = {}
    run_id = _agent_run_id_var.get()
    platform = _agent_platform_var.get()
    app_id = _agent_app_id_var.get()
    if run_id:
        headers["X-Agent-Run-Id"] = run_id
    if platform:
        headers["X-Agent-Platform"] = platform
    if app_id:
        headers["X-Agent-Application-Id"] = app_id
    return headers


def inject_trace_and_business_headers(carrier: dict[str, str]) -> None:
    """Inject W3C trace context and business headers into a carrier.

    This is the single entry point for all outbound HTTP requests to the
    AI gateway, ensuring traceparent and X-Agent-* headers are present.
    """
    _tracer = get_tracer()
    _tracer.inject_context(carrier)
    carrier.update(get_business_headers())

    # Diagnostic logging: verify trace context and business headers are injected
    current_span = trace.get_current_span()
    span_ctx = current_span.get_span_context() if current_span else None
    tp = carrier.get("traceparent", "MISSING")
    agent_run_id = carrier.get("X-Agent-Run-Id", "MISSING")
    if span_ctx and span_ctx.is_valid:
        trace_id = format(span_ctx.trace_id, "032x")
        span_id = format(span_ctx.span_id, "016x")
        logger.info(
            "inject_trace_headers: span=%s trace_id=%s span_id=%s "
            "-> traceparent=%s agent_run_id=%s",
            getattr(current_span, "name", "unknown"),
            trace_id,
            span_id,
            tp,
            agent_run_id,
        )
    else:
        logger.warning(
            "inject_trace_headers: NO active span — traceparent will not be injected. "
            "traceparent=%s agent_run_id=%s carrier_keys=%s",
            tp,
            agent_run_id,
            list(carrier.keys()),
        )


class TraceInjectingAsyncClient(httpx.AsyncClient):
    """httpx AsyncClient that injects W3C trace context into every request.

    Overrides ``send()`` instead of using ``event_hooks`` because the latter
    can be bypassed or lose OTel context in deep async chains (e.g. LangGraph's
    ``astream_events`` internal task scheduling). ``send()`` is the single
    entry point for all HTTP requests, guaranteeing trace headers are set.
    """

    async def send(self, request, *args, **kwargs):
        inject_trace_and_business_headers(request.headers)
        current_span = trace.get_current_span()
        span_ctx = current_span.get_span_context() if current_span else None
        if span_ctx and span_ctx.is_valid:
            logger.debug(
                "TraceInjectingAsyncClient.send: span=%s trace_id=%s url=%s",
                getattr(current_span, "name", "unknown"),
                format(span_ctx.trace_id, "032x"),
                request.url,
            )
        else:
            logger.warning(
                "TraceInjectingAsyncClient.send: no active span, traceparent may be missing. url=%s",
                request.url,
            )
        return await super().send(request, *args, **kwargs)


class TraceInjectingSyncClient(httpx.Client):
    """httpx Client that injects W3C trace context into every request.

    Synchronous counterpart of :class:`TraceInjectingAsyncClient`.
    """

    def send(self, request, *args, **kwargs):
        inject_trace_and_business_headers(request.headers)
        return super().send(request, *args, **kwargs)


class DeepAgentTracer:
    """Manages OpenTelemetry tracing for DeepAgent execution."""

    def __init__(
        self,
        service_name: str = "deepagent",
        otlp_endpoint: Optional[str] = None,
        sampling_rate: float = 1.0,
        export_protocol: str = "grpc",
        enabled: bool = True,
    ):
        """Initialize tracer.

        Args:
            service_name: Service name for tracing
            otlp_endpoint: OTLP exporter endpoint (defaults to env var)
            sampling_rate: Trace sampling rate (0.0 to 1.0)
            export_protocol: Export protocol - "grpc" or "http"
            enabled: Whether tracing is enabled
        """
        self.service_name = service_name
        self.otlp_endpoint = otlp_endpoint or os.getenv(
            "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"
        )
        self.sampling_rate = sampling_rate
        self.export_protocol = export_protocol.lower()
        self.enabled = enabled

        if not enabled:
            # No-op tracer when disabled
            self.tracer = trace.get_tracer(__name__)
            self.propagator = TraceContextTextMapPropagator()
            return

        # Bypass system proxy for OTLP export to local collector.
        # grpcio and requests both honor HTTP_PROXY/HTTPS_PROXY env vars;
        # without NO_PROXY, spans destined for 127.0.0.1:4317/4318 would be
        # routed through the system proxy and silently dropped.
        _bypass_proxy_for_endpoint(self.otlp_endpoint)

        # Initialize tracer provider with sampler
        resource = Resource.create({"service.name": service_name})
        sampler = ParentBased(TraceIdRatioBased(sampling_rate))
        provider = TracerProvider(resource=resource, sampler=sampler)

        # Add OTLP exporter based on protocol
        if self.export_protocol == "http":
            exporter = OTLPHttpSpanExporter(endpoint=self.otlp_endpoint)
        else:
            exporter = OTLPGrpcSpanExporter(endpoint=self.otlp_endpoint, insecure=True)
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
    export_protocol: str = "grpc",
    enabled: bool = True,
) -> DeepAgentTracer:
    """Initialize global tracer with custom configuration.

    Args:
        service_name: Service name for tracing
        otlp_endpoint: OTLP exporter endpoint
        sampling_rate: Trace sampling rate
        export_protocol: Export protocol - "grpc" or "http"
        enabled: Whether tracing is enabled

    Returns:
        Configured tracer instance
    """
    global _tracer
    _tracer = DeepAgentTracer(
        service_name=service_name,
        otlp_endpoint=otlp_endpoint,
        sampling_rate=sampling_rate,
        export_protocol=export_protocol,
        enabled=enabled,
    )
    return _tracer


def reinit_tracer(
    service_name: str = "deepagent",
    otlp_endpoint: Optional[str] = None,
    sampling_rate: float = 1.0,
    export_protocol: str = "grpc",
    enabled: bool = True,
) -> DeepAgentTracer:
    """Re-initialize global tracer with new configuration (hot reload).

    This shuts down the existing tracer provider and creates a new one.
    Use when OTel config is updated at runtime via the Settings UI.

    Args:
        service_name: Service name for tracing
        otlp_endpoint: OTLP exporter endpoint
        sampling_rate: Trace sampling rate
        export_protocol: Export protocol - "grpc" or "http"
        enabled: Whether tracing is enabled

    Returns:
        New configured tracer instance
    """
    global _tracer
    # Shut down existing provider to flush pending spans
    if _tracer is not None:
        try:
            provider = trace.get_tracer_provider()
            if hasattr(provider, "shutdown"):
                provider.shutdown()
        except Exception:
            pass

    # Reset the global TracerProvider so a new one can be set.
    # opentelemetry.trace.set_tracer_provider uses a Once guard that only
    # allows setting once; we reset both the provider reference and the
    # Once flag to permit hot-reload of tracing configuration.
    import opentelemetry.trace as _trace_mod
    _trace_mod._TRACER_PROVIDER = None
    _trace_mod._TRACER_PROVIDER_SET_ONCE._done = False

    _tracer = DeepAgentTracer(
        service_name=service_name,
        otlp_endpoint=otlp_endpoint,
        sampling_rate=sampling_rate,
        export_protocol=export_protocol,
        enabled=enabled,
    )
    return _tracer
