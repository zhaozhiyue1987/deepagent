# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置 - DeepAgent Windows EXE

使用方式（在 Windows 上）：
    1. 先构建前端：cd frontend-react && npm run build
    2. 安装 PyInstaller：pip install pyinstaller
    3. 打包：pyinstaller deepagent.spec
    4. 产物在 dist/deepagent.exe

GitHub Actions 会自动执行以上步骤。
"""

import os

block_cipher = None

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.abspath(SPEC))

# 后端源码目录
BACKEND_SRC = os.path.join(PROJECT_ROOT, 'deepagents', 'libs', 'deepagents')

# 前端构建产物
FRONTEND_DIST = os.path.join(PROJECT_ROOT, 'frontend-react', 'dist')

# 初始数据
INITIAL_DATA = os.path.join(PROJECT_ROOT, 'deepagents', 'data')

a = Analysis(
    [os.path.join(BACKEND_SRC, 'deepagents', 'main.py')],
    pathex=[BACKEND_SRC],
    binaries=[],
    datas=[
        # 前端静态文件打包到 _MEIPASS/frontend/
        (FRONTEND_DIST, 'frontend'),
        # 初始数据文件
        (os.path.join(INITIAL_DATA, 'apps.json'), 'data'),
        (os.path.join(INITIAL_DATA, 'mcp_servers.json'), 'data'),
    ] if os.path.isdir(FRONTEND_DIST) else [
        (os.path.join(INITIAL_DATA, 'apps.json'), 'data'),
        (os.path.join(INITIAL_DATA, 'mcp_servers.json'), 'data'),
    ],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
        'fastapi.staticfiles',
        'fastapi.responses',
        'langchain_openai',
        'langchain_core',
        'langchain_anthropic',
        'langchain_deepseek',
        'langchain_google_genai',
        'langgraph',
        'langgraph.checkpoint.sqlite.aio',
        'langgraph.checkpoint.sqlite',
        'opentelemetry.trace',
        'opentelemetry.sdk.trace',
        'opentelemetry.exporter.otlp.proto.grpc.trace_exporter',
        'opentelemetry.exporter.otlp.proto.http.trace_exporter',
        'pydantic',
        'pydantic._internal._core_utils',
        'aiosqlite',
        'httpx',
        'anyio',
        'anyio._backends',
        'anyio._backends._asyncio',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'PIL',
        'pytest',
        'tests',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='deepagent',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # 保留控制台窗口，方便查看日志
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # 可添加 icon='assets/icon.ico'
)
