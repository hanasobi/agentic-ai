# Block 5.5 -- MLflow Agent with Self-Hosted LLM (vLLM)

## What Is This?

Extension of Block 5.4: ChatAnthropic is replaced by ChatOpenAI (vLLM). The Qwen2.5-7B-Instruct-AWQ model runs as its own pod in the cluster. Everything stays cluster-internal -- no external traffic for LLM calls.

## What Changes

| File | Change |
|------|--------|
| `agent.py` | `ChatAnthropic` -> `ChatOpenAI` with `VLLM_BASE_URL` |
| `requirements.txt` | `langchain-anthropic` -> `langchain-openai` |
| `k8s/configmap.yaml` | `+ VLLM_BASE_URL`, `+ VLLM_MODEL` |
| `k8s/agent-deployment.yaml` | `ANTHROPIC_API_KEY` removed |
| `k8s/vllm-deployment.yaml` | **New**: vLLM pod with Qwen 2.5 7B on GPU |
| `k8s/vllm-service.yaml` | **New**: ClusterIP service for vLLM |

Unchanged: FastAPI server (`main.py` from Block 5.3), MCP tools, SQLite sessions, Langfuse tracing.

## Architecture

```
                         Cluster (ml-models Namespace)
  ┌──────────────────────────────────────────────────────────────────┐
  │                                                                  │
  │   mlflow-agent Pod                    vllm-qwen25-7b Pod        │
  │  ┌──────────────────┐               ┌──────────────────┐        │
  │  │ FastAPI :8080     │──ChatOpenAI──→│ vLLM :8000       │        │
  │  │ LangGraph Agent   │  (HTTP/REST)  │ Qwen 2.5 7B AWQ │        │
  │  │ MCP Client        │               │ OpenAI-compatible│        │
  │  │ Langfuse Tracing  │               │ GPU (1x)         │        │
  │  └──────┬─────────────┘               └──────────────────┘        │
  │         │ MCP (stdio)                                            │
  │         ▼                                                        │
  │   mlflow_server.py ──HTTP──→ MLflow Tracking Server              │
  │                                                                  │
  └──────────────────────────────────────────────────────────────────┘
```

## Setup

### 1. Prepare GPU node

The vLLM pod needs a GPU node with label and toleration:

```bash
# Label node (one-time)
kubectl label node <GPU_NODE> workload=gpu-vllm

# Verify
kubectl get nodes -l workload=gpu-vllm
```

### 2. HuggingFace secret (optional)

Qwen2.5-7B-Instruct-AWQ is an open model -- no token required. For higher download rate limits, optionally:

```bash
kubectl create secret generic huggingface-secret \
  --from-literal=HF_TOKEN=hf_... \
  --namespace ml-models
```

### 3. Deploy vLLM

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/vllm-deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/vllm-service.yaml
```

Startup takes 2--5 minutes (model download from HuggingFace):

```bash
# Follow startup
kubectl logs -n ml-models deploy/vllm-qwen25-7b -f

# Wait until ready
kubectl wait --for=condition=available deployment/vllm-qwen25-7b \
  -n ml-models --timeout=300s
```

### 4. Build the agent image

The build context is `phase-5-agentic-mlops/`:

```bash
docker buildx build \
  --platform linux/amd64 \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:vllm \
  -f block-5-self-hosted-llm/Dockerfile \
  --push \
  .
```

### 5. Deploy the agent

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/configmap.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/agent-deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/agent-service.yaml
```

**Alternatively via ArgoCD** -- significantly more convenient, since all k8s manifests are automatically synchronized:

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/argocd-app.yaml
```

ArgoCD then deploys all manifests from `k8s/` and keeps them in sync (`selfHeal: true`). Steps 3 and 5 are no longer needed.

## Execution

```bash
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080
```

### Simple query

```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-vllm", "query": "Welche Modelle sind registriert?"}'
```

### Query with tool calls

```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-vllm", "query": "Welche Modelle sind im Status Live?"}'
```

### Test session continuity

```bash
# First question
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Experimente gibt es?"}'

# Follow-up question (same session_id)
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Zeig mir die Runs vom ersten Experiment."}'
```

### Test vLLM directly (without agent)

```bash
kubectl port-forward -n ml-models svc/vllm-qwen25-7b 8000:8000

curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen2.5-7B-Instruct-AWQ",
    "messages": [{"role": "user", "content": "Hallo, wer bist du?"}],
    "max_tokens": 100
  }'
```

## Results

### Parallel tool calls work

Qwen 2.5 7B -- like Claude -- returns multiple `tool_use` blocks in a single response. When asked "Which models have Live status?", the model calls `get_model_aliases` for all 6 models in parallel.

Enabled by the vLLM flags:
```yaml
- "--enable-auto-tool-choice"
- "--tool-call-parser"
- "hermes"
```

### Latency Comparison (Langfuse Traces)

| | Claude Sonnet 4.6 | Qwen 2.5 7B (vLLM) |
|---|---|---|
| First LLM call | ~4.4s | ~3.4s |
| Total trace | ~17.4s | ~15.6s |
| Network | Internet roundtrip | Cluster-internal (<1ms) |
| Tool calls | 6x parallel | 6x parallel |

The shorter total runtime is explained by the elimination of internet latency -- all calls (LLM, MLflow, Langfuse) stay within the cluster.

**Claude Sonnet 4.6 (external):**

![Langfuse Trace — Sonnet](images/langfuse-sonnet-call.png)

**Qwen 2.5 7B via vLLM (cluster-internal):**

![Langfuse Trace — vLLM/Qwen](images/langfuse-vllm-qwen-call.png)

### Costs

| | Claude Sonnet 4.6 | Qwen 2.5 7B (vLLM) |
|---|---|---|
| LLM costs | Pay-per-token (Anthropic API) | GPU instance (~$0.50/h for g5.xlarge) |
| Break-even | Cheaper with few requests | Cheaper from ~100+ requests/day |
| External API key | Yes (ANTHROPIC_API_KEY) | No |

### What Langfuse Shows

The traces look identical to Block 5.4, with one difference:
- **Model**: `Qwen/Qwen2.5-7B-Instruct-AWQ` instead of `claude-sonnet-4-6`
- **Env**: `default` (no external API endpoint)
- Trace tree, tool calls, token usage -- everything is captured

## vLLM Configuration

| Parameter | Value | Meaning |
|---|---|---|
| `--dtype auto` | AWQ quantization | Automatic detection (INT4 for AWQ) |
| `--max-model-len 4096` | Context window | Limits GPU memory for KV cache |
| `--gpu-memory-utilization 0.88` | VRAM usage | 88% of GPU for model + KV cache |
| `--enable-auto-tool-choice` | Tool calling | vLLM automatically detects tool calls |
| `--tool-call-parser hermes` | Parser format | Hermes format (Qwen-compatible) |

## Comparison with Block 5.4

| | Block 5.4 (Claude) | Block 5.5 (vLLM) |
|---|---|---|
| LLM backend | Anthropic API (external) | vLLM in cluster (internal) |
| Model | Claude Sonnet 4.6 (>100B) | Qwen 2.5 7B AWQ |
| Code change | -- | 5 lines in `agent.py` |
| Data sovereignty | Prompts go to external service | Everything stays in the cluster |
| Dependency | ANTHROPIC_API_KEY | GPU node in the cluster |
| Response quality | Higher (larger model) | Good for structured tool tasks |
