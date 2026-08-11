# ====== Backend: DeepAgent FastAPI ======
FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 先安装 Python 依赖（利用 Docker 层缓存）
COPY docker/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# 复制后端代码
COPY deepagents/libs/deepagents/deepagents/ /app/deepagents/

# 复制初始数据（可被 volume 覆盖）
COPY deepagents/data/ /app/data/

# 复制启动脚本
COPY docker/backend/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# 环境变量默认值
ENV HOST=0.0.0.0
ENV PORT=18800
ENV DEEPAGENT_DATA_DIR=/app/data
ENV NO_PROXY=127.0.0.1,localhost,host.docker.internal

EXPOSE 18800

ENTRYPOINT ["/app/entrypoint.sh"]
