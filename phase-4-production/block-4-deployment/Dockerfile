FROM python:3.11-slim

WORKDIR /app

# Systemabhängigkeiten (fuer eventuelle C-Erweiterungen in langchain)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Erst nur requirements -- Docker-Layer-Cache nutzen
COPY phase-4-production/block-4-deployment/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Gesamtes Projekt kopieren (Agent-Code in Phase 3 + Guardrails in Phase 4 benoetigt)
COPY . /app/project

# Log-Verzeichnis fuer den Agenten (Phase 3 liest logs/oom.log etc.)
RUN mkdir -p /app/project/phase-3-multi-agent/block-2-handoff-evaluation/logs

ENV PYTHONPATH=/app/project
ENV PYTHONUNBUFFERED=1

# Uvicorn startet den FastAPI-Service
CMD ["uvicorn", "phase-4-production.block-4-deployment.app.main:app", \
     "--host", "0.0.0.0", "--port", "8000"]
