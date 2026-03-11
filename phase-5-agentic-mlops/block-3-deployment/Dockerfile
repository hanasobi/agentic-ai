# Build-Kontext: phase-5/
# docker build -t mlflow-agent:latest -f block-3-deployment/Dockerfile .

FROM python:3.11-slim

WORKDIR /app

# Dependencies installieren
COPY block-3-deployment/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# MCP Server aus Block 5.1 -- wird als Subprocess gestartet
COPY block-1-mlflow-mcp-server/server.py ./mlflow_server.py

# FastAPI App
COPY block-3-deployment/app/ ./

# Verzeichnis fuer SQLite-Datenbank (wird als PersistentVolume gemountet)
RUN mkdir -p /data

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
