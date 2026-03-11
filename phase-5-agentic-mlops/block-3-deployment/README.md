# Block 5.3 -- MLflow Agent: Deployment in the Cluster

## What Is This?

The MLflow analysis agent from Block 5.2 as a Kubernetes deployment. FastAPI REST API with persistent sessions (SQLite on EBS).

## Architecture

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

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/chat` | Ask a question (`session_id` + `query`) |
| `DELETE` | `/sessions/{id}` | Reset conversation history |
| `GET` | `/health` | Liveness check |

## Setup

### Create secret (one-time)
```bash
kubectl create secret generic mlflow-agent-secrets \
  --from-literal=ANTHROPIC_API_KEY=sk-ant-... \
  --namespace ml-models
```

### Adjust ConfigMap
`k8s/configmap.yaml`: Set `MLFLOW_TRACKING_URI` to the internal MLflow endpoint.

### Build and push the image
The build context is `phase-5-agentic-mlops/` (not `block-3-deployment/`), since `server.py` from Block 5.1 is needed:

```bash
# Run from phase-5-agentic-mlops/ — important for COPY paths in the Dockerfile
docker buildx build \
  --platform linux/amd64 \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:latest \
  -f block-3-deployment/Dockerfile \
  --push \
  .
```

`--platform linux/amd64`: only needed when building on Apple Silicon (arm64), since EKS nodes run on x86_64.

## Execution

### Deployment

```bash
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/configmap.yaml
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-3-deployment/k8s/service.yaml
```

Check status:
```bash
kubectl get pods -n ml-models
kubectl logs -n ml-models deploy/mlflow-agent
```

### Call the API

```bash
# Port-forward
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080

# Ask a question
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Modelle sind registriert?"}'

# Reset session
curl -X DELETE http://localhost:8080/sessions/hana
```

## Session Management

Sessions do **not expire automatically**. Each `session_id` stores the conversation history permanently in SQLite -- even across pod restarts (PVC on EBS).

Consequences:
- The SQLite file grows indefinitely without cleanup
- For a small team: manual `DELETE /sessions/{id}` is sufficient
- For larger usage: plan a cronjob for periodic deletion

## Teardown

```bash
# Stop pods only, data (PVC) is preserved:
kubectl delete deployment mlflow-agent -n ml-models

# Delete everything including PVC and EBS volume (ReclaimPolicy: Delete):
kubectl delete -f phase-5-agentic-mlops/block-3-deployment/k8s/
```

**Warning:** `kubectl delete -f deployment.yaml` deletes both the Deployment AND the PVC. Since the StorageClass has `ReclaimPolicy: Delete`, the EBS volume is also deleted -- all sessions are irrecoverably gone.

## Scaling and Limitations

`replicas: 1` is a hard requirement as long as SQLite is used. SQLite does not support concurrent write access from multiple processes.

For high availability (multiple replicas):
1. `AsyncSqliteSaver` -> `PostgresSaver` (RDS or StatefulSet)
2. `DATABASE_URL` instead of `DB_PATH` in the ConfigMap
3. MCP server as its own deployment with SSE transport (instead of stdio subprocess)

## Lesson Learned

**AsyncSqliteSaver, not SqliteSaver.** `SqliteSaver` uses `sqlite3` (sync). FastAPI and LangGraph call `await checkpointer.aget_tuple()` -- that doesn't work with a synchronous checkpointer. `AsyncSqliteSaver` is managed as an async context manager in the FastAPI lifespan.

**Subprocess doesn't automatically inherit env vars in Kubernetes.** Locally, the MCP subprocess inherits `MLFLOW_TRACKING_URI` from the shell. In a container, `MultiServerMCPClient` doesn't automatically pass env vars to the subprocess. Fix: `"env": {**os.environ}` -- explicitly pass the parent environment. "Works locally" and "works in a container" are two different statements.

**Set StorageClass explicitly.** A PVC without `storageClassName` stays `Pending` if no default is set. In the cluster, no StorageClass was marked as default -- set `gp3` explicitly (newer CSI driver, volume expansion possible).

**Lower recursion_limit.** LangGraph's default of 25 iterations is too generous. At 10 iterations with growing message history, approximately 15--20k tokens are generated per aborted request. When multiple sessions simultaneously enter a loop (e.g., MLflow outage), this adds up quickly.
