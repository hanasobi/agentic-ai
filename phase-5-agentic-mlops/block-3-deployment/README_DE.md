# Block 5.3 — MLflow Agent: Deployment im Cluster

## Was ist das?

Der MLflow-Analyse-Agent aus Block 5.2 als Kubernetes-Deployment.
FastAPI-REST-API mit persistenten Sessions (SQLite auf EBS).

## Architektur

```
Laptop
  └── kubectl port-forward → svc/mlflow-agent (Port 8080)
            │
            Pod: mlflow-agent
              ├── FastAPI (Port 8080)
              │     └── AsyncSqliteSaver → /data/sessions.db (EBS)
              └── subprocess: mlflow_server.py (MCP, stdio)
                      └── MLflow API → mlflow.ai-platform.svc:80
```

## Endpoints

| Methode | Pfad | Beschreibung |
|---------|------|--------------|
| `POST` | `/chat` | Frage stellen (`session_id` + `query`) |
| `DELETE` | `/sessions/{id}` | Konversationshistorie zurücksetzen |
| `GET` | `/health` | Liveness Check |

## Setup

### Secret anlegen (einmalig)
```bash
kubectl create secret generic mlflow-agent-secrets \
  --from-literal=ANTHROPIC_API_KEY=sk-ant-... \
  --namespace ml-models
```

### ConfigMap anpassen
`k8s/configmap.yaml`: `MLFLOW_TRACKING_URI` auf den internen MLflow-Endpunkt setzen.

### Image bauen und pushen
Build-Kontext ist `phase-5-agentic-mlops/` (nicht `block-3-deployment/`), da `server.py`
aus Block 5.1 benötigt wird:

```bash
# Aus phase-5-agentic-mlops/ ausführen — wichtig für COPY-Pfade im Dockerfile
docker buildx build \
  --platform linux/amd64 \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:latest \
  -f block-3-deployment/Dockerfile \
  --push \
  .
```

`--platform linux/amd64`: nur nötig beim Bauen auf Apple Silicon (arm64),
da EKS-Nodes auf x86_64 laufen.

## Ausführung

### Deployment

```bash
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/configmap.yaml
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/service.yaml
```

Status prüfen:
```bash
kubectl get pods -n ml-models
kubectl logs -n ml-models deploy/mlflow-agent
```

### API aufrufen

```bash
# Port-Forward
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080

# Frage stellen
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Modelle sind registriert?"}'

# Session zurücksetzen
curl -X DELETE http://localhost:8080/sessions/hana
```

## Session-Verwaltung

Sessions laufen **nicht automatisch ab**. Jede `session_id` speichert
die Konversationshistorie dauerhaft in SQLite — auch über Pod-Neustarts
hinweg (PVC auf EBS).

Konsequenzen:
- Die SQLite-Datei wächst unbegrenzt ohne Cleanup
- Für ein kleines Team: manuelles `DELETE /sessions/{id}` genügt
- Für größere Nutzung: Cronjob für periodisches Löschen einplanen

## Abbau

```bash
# Nur Pods stoppen, Daten (PVC) bleiben erhalten:
kubectl delete deployment mlflow-agent -n ml-models

# Alles löschen inkl. PVC und EBS-Volume (ReclaimPolicy: Delete):
kubectl delete -f phase-5-agentic-mlops/block-3-deployment/k8s/
```

**Achtung:** `kubectl delete -f deployment.yaml` löscht Deployment UND PVC.
Da die StorageClass `ReclaimPolicy: Delete` hat, wird das EBS-Volume
ebenfalls gelöscht — alle Sessions sind unwiederbringlich weg.

## Skalierung und Grenzen

`replicas: 1` ist eine harte Anforderung solange SQLite genutzt wird.
SQLite unterstützt keinen gleichzeitigen Schreibzugriff aus mehreren Prozessen.

Für Hochverfügbarkeit (mehrere Replicas):
1. `AsyncSqliteSaver` → `PostgresSaver` (RDS oder StatefulSet)
2. `DATABASE_URL` statt `DB_PATH` in der ConfigMap
3. MCP-Server als eigenes Deployment mit SSE-Transport (statt stdio-Subprocess)

## Lesson Learned

**AsyncSqliteSaver, nicht SqliteSaver.** `SqliteSaver` nutzt `sqlite3` (sync).
FastAPI und LangGraph rufen `await checkpointer.aget_tuple()` auf — das
funktioniert mit einem synchronen Checkpointer nicht. `AsyncSqliteSaver`
wird als async Context Manager im FastAPI Lifespan verwaltet.

**Subprocess erbt Env-Vars nicht automatisch in Kubernetes.** Lokal erbt
der MCP-Subprocess `MLFLOW_TRACKING_URI` aus der Shell. Im Container übergibt
`MultiServerMCPClient` Env-Vars nicht automatisch an den Subprocess.
Fix: `"env": {**os.environ}` — Parent-Umgebung explizit weitergeben.
"Funktioniert lokal" und "funktioniert im Container" sind zwei verschiedene
Aussagen.

**StorageClass explizit setzen.** Ein PVC ohne `storageClassName` bleibt
`Pending` wenn kein Default gesetzt ist. Im Cluster war keine StorageClass
als Default markiert — `gp3` explizit setzen (neuerer CSI-Treiber,
Volume-Expansion möglich).

**recursion_limit senken.** LangGraphs Default von 25 Iterationen ist zu
großzügig. Bei 10 Iterationen mit wachsender Message-History entstehen
~15–20k Tokens pro abgebrochenem Request. Wenn mehrere Sessions gleichzeitig
in einem Loop landen (z.B. MLflow-Outage), summiert sich das schnell.
