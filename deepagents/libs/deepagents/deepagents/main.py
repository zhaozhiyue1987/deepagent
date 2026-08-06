"""Main entry point for DeepAgent server."""

import os
import sys
import uvicorn

# Add parent directory to path to import deepagents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deepagents.server import app
from deepagents.error_handler import init_error_handler


def main():
    """Start the DeepAgent server.

    OTel tracer initialization is handled by server.py lifespan via
    ConfigManager (reads data/config.json, falls back to env vars).
    """
    max_retries = int(os.getenv("MAX_RETRIES", "3"))
    init_error_handler(max_retries=max_retries)

    # Start server
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "18800"))
    reload = os.getenv("RELOAD", "false").lower() == "true"

    print(f"Starting DeepAgent server on {host}:{port}")

    uvicorn.run(
        "deepagents.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()
