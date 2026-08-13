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

# 初始数据文件（空模板，打包时内嵌到 exe）
INITIAL_DATA = os.path.join(PROJECT_ROOT, 'deepagents', 'initial_data')

# 收集实际存在的数据文件，避免 PyInstaller 因文件缺失而失败
_data_files = []
for _name in ('apps.json', 'mcp_servers.json', 'config.json'):
    _p = os.path.join(INITIAL_DATA, _name)
    if os.path.isfile(_p):
        _data_files.append((_p, 'data'))

# 构建数据文件列表（前端 + 初始数据）
_datas = []
if os.path.isdir(FRONTEND_DIST):
    _datas.append((FRONTEND_DIST, 'frontend'))
_datas.extend(_data_files)

a = Analysis(
    [os.path.join(BACKEND_SRC, 'deepagents', 'main.py')],
    pathex=[BACKEND_SRC],
    binaries=[],
    datas=_datas,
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
