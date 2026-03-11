# Block 5.4 -- MLflow Agent: Tracing with Langfuse

## What Is This?

Extension of Block 5.3 with Langfuse tracing. The only code change: `run_agent()` receives a `CallbackHandler`. Deployment via ArgoCD (GitOps).

## What Changes

| File | Change |
|------|--------|
| `agent.py` | `CallbackHandler` in `run_agent()` + `recursion_limit: 10` |
| `requirements.txt` | `+ langchain, + langfuse>=3.0.0` |
| `Dockerfile` | `agent.py` from Block 5.4, `main.py` from Block 5.3 |
| `k8s/configmap.yaml` | `+ LANGFUSE_HOST` (with port 3000) |
| `k8s/deployment.yaml` | `+ LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY` from Secret |
| `argocd-app.yaml` | ArgoCD Application for GitOps deployment |

## Langfuse v3 API

```python
# Import (v3 — no longer langfuse.callback)
from langfuse.langchain import CallbackHandler

# session_id via metadata (no longer a constructor parameter in v3)
handler = CallbackHandler()
config = {
    "configurable": {"thread_id": session_id},
    "callbacks": [handler],
    "metadata": {"langfuse_session_id": session_id},
    "recursion_limit": 10,
}
```

## What Langfuse Shows

For each `/chat` request, a trace appears with:

- **Trace tree**: `agent` -> `tools` -> `agent` -> ... (each iteration visible)
- **LLM calls**: Input messages, output, token usage, costs
- **Tool calls**: Name, arguments, result -- parallel when Claude returns multiple `tool_use` blocks (visible as parallel spans in the trace)
- **Latency**: How long each tool call took (MLflow API response time)
- **Session overview**: All traces for a `session_id` grouped via `langfuse_session_id` in the metadata

## Langfuse Backend Architecture

Langfuse uses four components, each optimized for its purpose:

| Component | Purpose |
|-----------|---------|
| **PostgreSQL** | Relational master data: users, projects, prompts, scores, datasets |
| **ClickHouse** | Analytical trace data: spans, generations, token usage, latency metrics |
| **Redis** | Worker queue for asynchronous ingestion, session cache, rate limiting |
| **S3** | Large payloads (LLM responses, multimedia), exports |

```
LLM Call → Redis (Queue) → Worker → ClickHouse (Traces/Metrics)
                                   → PostgreSQL (relational data)
                                   → S3 (large payloads)
```

**Why not everything in PostgreSQL?** PostgreSQL (row store) is optimized for point queries ("Give me Trace X"). ClickHouse (column store) is optimized for analytical queries ("Average latency of all tool calls over the last 7 days") -- orders of magnitude faster with millions of traces.

## Comparison with Block 4.1 (LangSmith)

| | LangSmith | Langfuse |
|-|-----------|---------|
| Hosting | Cloud (LangChain SaaS) | Self-hosted (own cluster) |
| Data privacy | Traces go to an external service | Data stays internal |
| Setup | Env vars, zero config | Helm install + LANGFUSE_HOST |
| Integration | Automatic via env | LangChain CallbackHandler |
| Costs | Free tier + pay-per-use | Infrastructure costs |

## Setup

### 1. Create Langfuse secret (one-time)

```bash
kubectl create secret generic langfuse-agent-secrets \
  --from-literal=LANGFUSE_PUBLIC_KEY=pk-lf-... \
  --from-literal=LANGFUSE_SECRET_KEY=sk-lf-... \
  --namespace ml-models
```

Public key and secret key: Langfuse UI -> Settings -> API Keys.

### 2. Create ArgoCD repository secret

ArgoCD requires a **classic** GitHub PAT (`ghp_...`). Fine-grained PATs (`github_pat_...`) are not supported by older ArgoCD versions:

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

### 3. Build and push image

The build context is `phase-5-agentic-mlops/`. `--no-cache` ensures that changed requirements are reinstalled (Docker otherwise caches the pip layer):

```bash
docker buildx build \
  --platform linux/amd64 \
  --no-cache \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:tracing \
  -f block-4-tracing/Dockerfile \
  --push \
  .
```

### 4. Deploy ArgoCD Application

```bash
kubectl apply -f phase-5-agentic-mlops/block-4-tracing/argocd-app.yaml
```

From this point on: commit + push -> ArgoCD syncs automatically (`selfHeal: true` overwrites manual kubectl changes).

When updating the image with the same tag, restart the pod:

```bash
kubectl rollout restart deployment/mlflow-agent -n ml-models
```

## Execution

```bash
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080

curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Modelle sind registriert?"}'
```

The agent calls `list_registered_models` and returns a formatted overview of all registered models with versions and categories:

![Agent Call](images/agent-call.png)

### Check traces in Langfuse

```bash
kubectl port-forward -n ai-platform svc/langfuse-web 3000:3000
```

Browser: `http://localhost:3000` -> The trace appears under `langfuse_session_id` "hana".

![Langfuse UI Tracing](images/langfuse-ui-tracing.png)

On the left the trace tree (`agent` -> `tools` -> `agent`), on the right the full LLM response with token usage and costs.

## Cleanup

```bash
kubectl delete -f phase-5-agentic-mlops/block-4-tracing/argocd-app.yaml
```

## Lesson Learned

**Callback pattern: Integration without code changes.** The Langfuse integration consists of two lines (`CallbackHandler()` + `config["callbacks"]`). No node, no tool, no prompt was changed. Tracing is a cross-cutting concern that remains orthogonal to the business logic. The same pattern allows multiple handlers simultaneously or removing tracing entirely -- without touching a single line of agent code.

**Parallel tool calls visible in the trace.** Claude returns multiple `tool_use` blocks in a single response, and LangGraph's `ToolNode` processes them in parallel. In the trace: one `agent` span with 6 parallel `tool` spans -- instead of 6 sequential agent-tool cycles. This significantly reduces latency and token usage.

**Growing sessions are a hidden cost problem.** LangGraph persists the complete message history per `thread_id`. After 20 messages, you're paying for thousands of tokens that are irrelevant to the current question. Countermeasures: history trimming, summarization, or explicit session reset.

**Self-hosted protects against four risks.**

1. **Data sovereignty**: LLM traces contain complete prompts and responses. With sensitive data (internal documents, customer data), this is a compliance problem.
2. **API instability**: The cloud provider can change or deprecate APIs. Our Langfuse v3 migration (`session_id` removed from the constructor) shows that this really happens.
3. **Latency**: Traces must travel over the internet to the cloud service. In the cluster, traffic stays internal -- lower latency, no dependency on external reachability.
4. **Cost at scale**: Cloud tracing is billed per event. With many agents and high throughput, this adds up. Self-hosted scales with your own infrastructure.
