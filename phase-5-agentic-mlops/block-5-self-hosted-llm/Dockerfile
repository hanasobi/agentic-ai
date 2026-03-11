# Build-Kontext: phase-5/
#
# Aenderungen vs. block-4-tracing/Dockerfile:
#   - requirements.txt aus block-5 (langchain-openai statt langchain-anthropic)
#   - agent.py aus block-5 (ChatOpenAI statt ChatAnthropic)
#   - main.py unveraendert aus block-3-deployment/app/

FROM python:3.11-slim
WORKDIR /app

COPY block-5-self-hosted-llm/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY block-1-mlflow-mcp-server/server.py ./mlflow_server.py
COPY block-3-deployment/app/main.py ./
COPY block-5-self-hosted-llm/agent.py ./

RUN mkdir -p /data

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
