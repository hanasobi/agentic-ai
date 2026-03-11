# Build-Kontext: phase-5/  (nicht block-4-tracing/)
#
# Aenderungen vs. block-3-deployment/Dockerfile:
#   - requirements.txt aus block-4-tracing (+ langfuse)
#   - agent.py aus block-4-tracing (+ CallbackHandler)
#   - main.py unveraendert aus block-3-deployment/app/

FROM python:3.11-slim
WORKDIR /app

COPY block-4-tracing/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY block-1-mlflow-mcp-server/server.py ./mlflow_server.py
COPY block-3-deployment/app/main.py ./
COPY block-4-tracing/agent.py ./

RUN mkdir -p /data

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
