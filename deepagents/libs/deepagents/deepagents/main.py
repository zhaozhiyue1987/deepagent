"""Main entry point for DeepAgent server."""

import os
import sys
import threading
import time
import urllib.request
import webbrowser
import uvicorn

# Add parent directory to path to import deepagents
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deepagents.server import app
from deepagents.error_handler import init_error_handler


def _open_browser_delayed(url: str, timeout: float = 60.0, check_interval: float = 1.0):
    """等待服务就绪后再打开浏览器，避免过早打开导致连接失败。

    轮询健康检查直到服务可访问，或超过 timeout 秒后放弃。
    """
    def _open():
        health = url.rstrip("/") + "/health"
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(health, timeout=2) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                pass
            time.sleep(check_interval)
        try:
            webbrowser.open(url)
        except Exception:
            pass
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
        print(f"Browser will open at {browser_url} once the server is ready...")

    uvicorn.run(
        "deepagents.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()
