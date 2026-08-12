"""Main entry point for DeepAgent server."""

import os
import sys
import threading
import time
import webbrowser
import uvicorn

# Add parent directory to path to import deepagents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deepagents.server import app
from deepagents.error_handler import init_error_handler


def _open_browser_delayed(url: str, delay: float = 2.0):
    """延迟打开浏览器，等待服务启动完成。"""
    def _open():
        time.sleep(delay)
        webbrowser.open(url)
    threading.Thread(target=_open, daemon=True).start()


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
    open_browser = os.getenv("OPEN_BROWSER", "true").lower() == "true"

    # exe 模式下自动打开浏览器
    is_frozen = getattr(sys, 'frozen', False)
    if is_frozen and open_browser:
        browser_url = f"http://localhost:{port}"
        _open_browser_delayed(browser_url)

    print(f"Starting DeepAgent server on {host}:{port}")
    if is_frozen:
        print(f"Running as executable, data dir: {os.path.join(os.path.dirname(sys.executable), 'data')}")
        print(f"Browser will open at http://localhost:{port} in 2 seconds...")

    uvicorn.run(
        "deepagents.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()
