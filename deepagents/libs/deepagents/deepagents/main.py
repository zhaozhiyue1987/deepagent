"""Main entry point for DeepAgent server."""

import os
import sys
import uvicorn

# Add parent directory to path to import deepagents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deepagents.server import app
from deepagents.otel_config import init_tracer
from deepagents.error_handler import init_error_handler


def main():
    """Start the DeepAgent server."""
    # Initialize components
    otel_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
    service_name = os.getenv("OTEL_SERVICE_NAME", "deepagent")
    init_tracer(service_name=service_name, otlp_endpoint=otel_endpoint)
    
    max_retries = int(os.getenv("MAX_RETRIES", "3"))
    init_error_handler(max_retries=max_retries)
    
    # Start server
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "18800"))
    reload = os.getenv("RELOAD", "false").lower() == "true"
    
    print(f"Starting DeepAgent server on {host}:{port}")
    print(f"OTEL endpoint: {otel_endpoint}")
    print(f"Service name: {service_name}")
    
    uvicorn.run(
        "deepagents.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()
