# Block 4.4 – Deployment & Operations

## Was ist das?

Ein Agent ist zunächst eine Python-Funktion — andere Systeme können ihn nicht
aufrufen. Ohne API ist er nutzlos. Dieser Block macht den SRE-Incident-Agenten
aus Phase 3 als FastAPI REST-Service verfügbar.

Das Deployment nutzt Docker Compose für lokale Demonstrationszwecke. Echtes
Produktions-Deployment auf einem Kubernetes-Cluster folgt in Phase 5.

## Struktur

```
block-4-deployment/
  app/
    __init__.py
    main.py          # FastAPI-App, 3 Endpoints
    agent.py         # Agent-Runner (LangGraph + GuardrailSuite)
    models.py        # Pydantic Request/Response-Modelle
  Dockerfile
  docker-compose.yml
  requirements.txt
  .env.example
```

## Setup

```bash
# Virtuelle Umgebung
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Environment
cp .env.example .env
# .env editieren: ANTHROPIC_API_KEY setzen
```

## Ausführung

```bash
# Starten (aus Projekt-Root: agentic-ai/)
uvicorn phase-4-production.block-4-deployment.app.main:app --reload
```

## API

### POST /incidents
Incident zur Analyse einreichen. Gibt sofort eine `job_id` zurück.

```bash
curl -X POST http://localhost:8000/incidents \
  -H "Content-Type: application/json" \
  -d '{"incident": "ALERT: api-server Pod crasht. OOMKilled. 5x Neustart.", "log_path": "logs/oom.log"}'
```

Response (HTTP 202):
```json
{"job_id": "abc-123", "status": "pending", "message": "Incident angenommen..."}
```

### GET /incidents/{job_id}
Status und Ergebnis eines Jobs abfragen.

```bash
curl http://localhost:8000/incidents/abc-123
```

Response wenn fertig (HTTP 200):
```json
{
  "job_id": "abc-123",
  "status": "completed",
  "error_category": "oom",
  "report": "...",
  "step_count": 4,
  "llm_calls": 3
}
```

Status-Werte: `pending` → `running` → `completed` / `failed`

### GET /health
Liveness-Check.

```bash
curl http://localhost:8000/health
```

Response: `{"status": "ok", "jobs_tracked": 5}`

### Swagger UI
Unter http://localhost:8000/docs (automatisch von FastAPI generiert).

## Docker

```bash
# Aus Projekt-Root bauen und starten
docker-compose -f phase-4-production/block-4-deployment/docker-compose.yml up --build
```

## Guardrails im API-Betrieb

Der Agent läuft mit der Standard-`GuardrailSuite`:
- **Injection Detection**: aktiv (Input-Check vor Agent-Start)
- **Circuit Breaker**: max. 5 Wiederholungen pro Node
- **Budget**: max. 15 Steps, 10 LLM-Calls
- **Output-Validierung**: aktiv (Pydantic-Check nach Abschluss)
- **HITL**: deaktiviert (würde API blockieren; eignet sich nur für CLI-Betrieb)

Guardrail-Fehler landen als `status=failed` mit `error`-Feld im Job-Ergebnis.

## Produktions-Erweiterungen (Out of Scope)

| Feature | Demo | Produktion |
|---------|------|------------|
| Job-Store | In-Memory-Dict | Redis |
| Worker | asyncio.create_task | Celery |
| Mehrere Instanzen | Nicht möglich | Redis-Koordination |
| Job-Persistenz | Verloren bei Neustart | Redis / DB |

## Lesson Learned

**Synchroner Agent in asynchroner API.** `await run_incident()` funktioniert
nicht — `await` geht nur mit `async`-Funktionen, LangGraph-Calls sind synchron.
`run_in_executor()` delegiert die synchrone Funktion an einen Thread-Pool.
Ohne das wäre die API während jedes Agent-Runs eingefroren.

**Der kompilierte LangGraph-Graph ist stateless** — wie eine Flask-View-Funktion.
Parallele Runs sind sicher, weil jeder `graph.invoke(state)`-Call seinen eigenen
State-Dict bekommt. Der echte Parallelitäts-Engpass ist der Thread-Pool: bei
mehr gleichzeitigen Runs als verfügbaren Threads müssen Requests warten.

**Authentifizierung ist die kritischste Lücke.** Ohne API-Key kann jeder
beliebig viele Incidents einreichen — unkontrollierte Kosten, kein Audit-Trail.
Job-Persistenz (Redis statt In-Memory-Dict) ist die zweite: bei jedem Neustart
gehen alle laufenden Jobs verloren.
