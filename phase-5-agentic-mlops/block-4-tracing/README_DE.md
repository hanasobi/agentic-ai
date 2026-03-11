# Block 5.4 — MLflow Agent: Tracing mit Langfuse

## Was ist das?

Erweiterung von Block 5.3 um Langfuse Tracing.
Einzige Code-Änderung: `run_agent()` bekommt einen `CallbackHandler`.
Deployment via ArgoCD (GitOps).

## Was sich ändert

| Datei | Änderung |
|-------|-----------|
| `agent.py` | `CallbackHandler` in `run_agent()` + `recursion_limit: 10` |
| `requirements.txt` | `+ langchain, + langfuse>=3.0.0` |
| `Dockerfile` | `agent.py` aus Block 5.4, `main.py` aus Block 5.3 |
| `k8s/configmap.yaml` | `+ LANGFUSE_HOST` (mit Port 3000) |
| `k8s/deployment.yaml` | `+ LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY` aus Secret |
| `argocd-app.yaml` | ArgoCD Application für GitOps-Deployment |

## Langfuse v3 API

```python
# Import (v3 — nicht mehr langfuse.callback)
from langfuse.langchain import CallbackHandler

# session_id via metadata (nicht mehr Konstruktor-Parameter in v3)
handler = CallbackHandler()
config = {
    "configurable": {"thread_id": session_id},
    "callbacks": [handler],
    "metadata": {"langfuse_session_id": session_id},
    "recursion_limit": 10,
}
```

## Was Langfuse zeigt

Für jeden `/chat`-Request erscheint ein Trace mit:

- **Trace-Baum**: `agent` → `tools` → `agent` → ... (jede Iteration sichtbar)
- **LLM-Calls**: Input-Messages, Output, Token-Verbrauch, Kosten
- **Tool-Calls**: Name, Argumente, Ergebnis — parallel wenn Claude mehrere
  `tool_use`-Blöcke zurückgibt (sichtbar als parallele Spans im Trace)
- **Latenz**: Wie lange hat jeder Tool-Call gedauert (MLflow API Antwortzeit)
- **Session-Übersicht**: Alle Traces einer `session_id` gruppiert via
  `langfuse_session_id` in den Metadaten

## Langfuse Backend-Architektur

Langfuse nutzt vier Komponenten, jede optimiert für ihren Zweck:

| Komponente | Aufgabe |
|------------|---------|
| **PostgreSQL** | Relationale Stammdaten: Benutzer, Projekte, Prompts, Scores, Datasets |
| **ClickHouse** | Analytische Trace-Daten: Spans, Generations, Token-Nutzung, Latenz-Metriken |
| **Redis** | Worker-Queue für asynchrone Ingestion, Session-Cache, Rate Limiting |
| **S3** | Große Payloads (LLM-Responses, Multimedia), Exports |

```
LLM-Call → Redis (Queue) → Worker → ClickHouse (Traces/Metriken)
                                   → PostgreSQL (relationale Daten)
                                   → S3 (große Payloads)
```

**Warum nicht alles in PostgreSQL?** PostgreSQL (Row-Store) ist optimiert für
Punkt-Abfragen ("Gib mir Trace X"). ClickHouse (Column-Store) ist optimiert
für analytische Abfragen ("Durchschnittliche Latenz aller Tool-Calls der
letzten 7 Tage") — bei Millionen von Traces um Größenordnungen schneller.

## Vergleich mit Block 4.1 (LangSmith)

| | LangSmith | Langfuse |
|-|-----------|---------|
| Hosting | Cloud (LangChain SaaS) | Self-hosted (eigener Cluster) |
| Datenschutz | Traces gehen nach extern | Daten bleiben intern |
| Setup | Env-Vars, zero config | Helm-Install + LANGFUSE_HOST |
| Integration | Automatisch via Env | LangChain CallbackHandler |
| Kosten | Free tier + Pay-per-use | Infrastructure-Kosten |

## Setup

### 1. Langfuse Secret anlegen (einmalig)

```bash
kubectl create secret generic langfuse-agent-secrets \
  --from-literal=LANGFUSE_PUBLIC_KEY=pk-lf-... \
  --from-literal=LANGFUSE_SECRET_KEY=sk-lf-... \
  --namespace ml-models
```

Public Key und Secret Key: Langfuse UI → Settings → API Keys.

### 2. ArgoCD Repository-Secret anlegen

ArgoCD benötigt einen **classic** GitHub PAT (`ghp_...`).
Fine-grained PATs (`github_pat_...`) werden von älteren ArgoCD-Versionen
nicht unterstützt:

```bash
kubectl create secret generic repo-agentic-ai \
  --namespace argocd \
  --from-literal=type=git \
  --from-literal=url=https://github.com/hanasobi/agentic-ai \
  --from-literal=username=hanasobi \
  --from-literal=password=ghp_...

kubectl label secret repo-agentic-ai \
  argocd.argoproj.io/secret-type=repository \
  -n argocd
```

### 3. Image bauen und pushen

Build-Kontext ist `phase-5-agentic-mlops/`. `--no-cache` stellt sicher, dass geänderte
Requirements neu installiert werden (Docker cached sonst den pip-Layer):

```bash
docker buildx build \
  --platform linux/amd64 \
  --no-cache \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:tracing \
  -f block-4-tracing/Dockerfile \
  --push \
  .
```

### 4. ArgoCD Application ausrollen

```bash
kubectl apply -f phase-5-agentic-mlops/block-4-tracing/argocd-app.yaml
```

Ab diesem Moment: commit + push → ArgoCD synct automatisch (`selfHeal: true`
überschreibt manuelle kubectl-Änderungen).

Bei Image-Updates mit gleichem Tag den Pod neustarten:

```bash
kubectl rollout restart deployment/mlflow-agent -n ml-models
```

## Ausführung

```bash
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080

curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Modelle sind registriert?"}'
```

Der Agent ruft `list_registered_models` auf und liefert eine formatierte Übersicht
aller registrierten Modelle mit Versionen und Kategorien:

![Agent Call](images/agent-call.png)

### Traces in Langfuse prüfen

```bash
kubectl port-forward -n ai-platform svc/langfuse-web 3000:3000
```

Browser: `http://localhost:3000` → Trace erscheint unter `langfuse_session_id` "hana".

![Langfuse UI Tracing](images/langfuse-ui-tracing.png)

Links der Trace-Baum (`agent` → `tools` → `agent`), rechts die vollständige
LLM-Response mit Token-Verbrauch und Kosten.

## Aufräumen

```bash
kubectl delete -f phase-5-agentic-mlops/block-4-tracing/argocd-app.yaml
```

## Lesson Learned

**Callback-Pattern: Integration ohne Code-Änderung.** Die Langfuse-Integration
besteht aus zwei Zeilen (`CallbackHandler()` + `config["callbacks"]`). Kein
Node, kein Tool, kein Prompt wurde geändert. Tracing ist ein Cross-Cutting
Concern, der orthogonal zur Geschäftslogik bleibt. Dasselbe Pattern erlaubt
mehrere Handler gleichzeitig oder das Entfernen des Tracings — ohne eine
Zeile Agent-Code anzufassen.

**Parallele Tool-Calls im Trace sichtbar.** Claude gibt mehrere
`tool_use`-Blöcke in einer Response zurück, und LangGraphs `ToolNode`
verarbeitet sie parallel. Im Trace: ein `agent`-Span mit 6 parallelen
`tool`-Spans — statt 6 sequentieller Agent-Tool-Zyklen. Das reduziert
Latenz und Token-Verbrauch erheblich.

**Wachsende Sessions sind ein verstecktes Kostenproblem.** LangGraph
persistiert den kompletten Message-Verlauf pro `thread_id`. Nach 20
Nachrichten zahlt man für tausende Tokens, die für die aktuelle Frage
irrelevant sind. Gegenstrategien: History-Trimming, Summarization oder
explizites Session-Reset.

**Self-hosted schützt vor vier Risiken.**

1. **Datensouveränität**: LLM-Traces enthalten vollständige
   Prompts und Antworten. Bei sensiblen Daten (interne Dokumente,
   Kundendaten) ist das ein Compliance-Problem.
2. **API-Instabilität**: Der Cloud-Anbieter kann APIs ändern
   oder deprecaten. Unsere Langfuse-v3-Migration (`session_id`
   aus dem Konstruktor entfernt) zeigt, dass das real passiert.
3. **Latenz**: Traces müssen über das Internet zum Cloud-Service.
   Im Cluster bleibt der Traffic intern — niedrigere Latenz,
   keine Abhängigkeit von externer Erreichbarkeit.
4. **Kosten bei Skalierung**: Cloud-Tracing wird pro Event
   abgerechnet. Bei vielen Agents und hohem Durchsatz summiert
   sich das. Self-hosted skaliert mit der eigenen Infrastruktur.
