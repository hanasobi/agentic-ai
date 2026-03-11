# Block 5.5 — MLflow Agent mit Self-Hosted LLM (vLLM)

## Was ist das?

Erweiterung von Block 5.4: ChatAnthropic wird durch ChatOpenAI (vLLM) ersetzt.
Das Qwen2.5-7B-Instruct-AWQ Modell läuft als eigener Pod im Cluster.
Alles bleibt cluster-intern — kein Traffic nach extern für LLM-Calls.

## Was sich ändert

| Datei | Änderung |
|-------|-----------|
| `agent.py` | `ChatAnthropic` → `ChatOpenAI` mit `VLLM_BASE_URL` |
| `requirements.txt` | `langchain-anthropic` → `langchain-openai` |
| `k8s/configmap.yaml` | `+ VLLM_BASE_URL`, `+ VLLM_MODEL` |
| `k8s/agent-deployment.yaml` | `ANTHROPIC_API_KEY` entfernt |
| `k8s/vllm-deployment.yaml` | **Neu**: vLLM Pod mit Qwen 2.5 7B auf GPU |
| `k8s/vllm-service.yaml` | **Neu**: ClusterIP Service für vLLM |

Unverändert: FastAPI-Server (`main.py` aus Block 5.3), MCP-Tools,
SQLite-Sessions, Langfuse-Tracing.

## Architektur

```
                         Cluster (ml-models Namespace)
  ┌──────────────────────────────────────────────────────────────────┐
  │                                                                  │
  │   mlflow-agent Pod                    vllm-qwen25-7b Pod        │
  │  ┌──────────────────┐               ┌──────────────────┐        │
  │  │ FastAPI :8080     │──ChatOpenAI──→│ vLLM :8000       │        │
  │  │ LangGraph Agent   │  (HTTP/REST)  │ Qwen 2.5 7B AWQ │        │
  │  │ MCP Client        │               │ OpenAI-kompatibel│        │
  │  │ Langfuse Tracing  │               │ GPU (1x)         │        │
  │  └──────┬─────────────┘               └──────────────────┘        │
  │         │ MCP (stdio)                                            │
  │         ▼                                                        │
  │   mlflow_server.py ──HTTP──→ MLflow Tracking Server              │
  │                                                                  │
  └──────────────────────────────────────────────────────────────────┘
```

## Setup

### 1. GPU-Node vorbereiten

Der vLLM-Pod braucht eine GPU-Node mit Label und Toleration:

```bash
# Node labeln (einmalig)
kubectl label node <GPU_NODE> workload=gpu-vllm

# Prüfen
kubectl get nodes -l workload=gpu-vllm
```

### 2. HuggingFace Secret (optional)

Qwen2.5-7B-Instruct-AWQ ist ein offenes Modell — kein Token nötig.
Für höhere Download-Rate-Limits optional:

```bash
kubectl create secret generic huggingface-secret \
  --from-literal=HF_TOKEN=hf_... \
  --namespace ml-models
```

### 3. vLLM deployen

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/vllm-deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/vllm-service.yaml
```

Startup dauert 2–5 Minuten (Modell-Download von HuggingFace):

```bash
# Startup verfolgen
kubectl logs -n ml-models deploy/vllm-qwen25-7b -f

# Warten bis Ready
kubectl wait --for=condition=available deployment/vllm-qwen25-7b \
  -n ml-models --timeout=300s
```

### 4. Agent-Image bauen

Build-Kontext ist `phase-5-agentic-mlops/`:

```bash
docker buildx build \
  --platform linux/amd64 \
  -t <account>.dkr.ecr.<region>.amazonaws.com/mlflow-agent:vllm \
  -f block-5-self-hosted-llm/Dockerfile \
  --push \
  .
```

### 5. Agent deployen

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/configmap.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/agent-deployment.yaml
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/k8s/agent-service.yaml
```

**Alternativ via ArgoCD** — deutlich komfortabler, da alle k8s-Manifeste
automatisch synchronisiert werden:

```bash
kubectl apply -f phase-5-agentic-mlops/block-5-self-hosted-llm/argocd-app.yaml
```

ArgoCD deployt dann alle Manifeste aus `k8s/` und hält sie synchron
(`selfHeal: true`). Schritte 3 und 5 entfallen damit.

## Ausführung

```bash
kubectl port-forward -n ml-models svc/mlflow-agent 8080:8080
```

### Einfache Abfrage

```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-vllm", "query": "Welche Modelle sind registriert?"}'
```

### Abfrage mit Tool-Calls

```bash
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-vllm", "query": "Welche Modelle sind im Status Live?"}'
```

### Session-Kontinuität testen

```bash
# Erste Frage
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Welche Experimente gibt es?"}'

# Folgefrage (gleiche session_id)
curl -X POST http://localhost:8080/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "hana", "query": "Zeig mir die Runs vom ersten Experiment."}'
```

### vLLM direkt testen (ohne Agent)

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

## Ergebnisse

### Parallele Tool-Calls funktionieren

Qwen 2.5 7B gibt — wie Claude — mehrere `tool_use`-Blöcke in einer
Response zurück. Bei der Frage "Welche Modelle sind im Status Live?"
ruft das Modell `get_model_aliases` für alle 6 Modelle parallel ab.

Ermöglicht durch die vLLM-Flags:
```yaml
- "--enable-auto-tool-choice"
- "--tool-call-parser"
- "hermes"
```

### Latenz-Vergleich (Langfuse-Traces)

| | Claude Sonnet 4.6 | Qwen 2.5 7B (vLLM) |
|---|---|---|
| Erster LLM-Call | ~4.4s | ~3.4s |
| Gesamter Trace | ~17.4s | ~15.6s |
| Netzwerk | Internet-Roundtrip | Cluster-intern (<1ms) |
| Tool-Calls | 6x parallel | 6x parallel |

Die kürzere Gesamtlaufzeit erklärt sich durch den Wegfall der
Internet-Latenz — alle Calls (LLM, MLflow, Langfuse) bleiben
im Cluster.

**Claude Sonnet 4.6 (extern):**

![Langfuse Trace — Sonnet](images/langfuse-sonnet-call.png)

**Qwen 2.5 7B via vLLM (cluster-intern):**

![Langfuse Trace — vLLM/Qwen](images/langfuse-vllm-qwen-call.png)

### Kosten

| | Claude Sonnet 4.6 | Qwen 2.5 7B (vLLM) |
|---|---|---|
| LLM-Kosten | Pay-per-Token (Anthropic API) | GPU-Instanz (~$0.50/h für g5.xlarge) |
| Break-even | Bei wenigen Anfragen günstiger | Ab ~100+ Anfragen/Tag günstiger |
| Externer API-Key | Ja (ANTHROPIC_API_KEY) | Nein |

### Was Langfuse zeigt

Die Traces sehen identisch aus wie in Block 5.4, mit einem Unterschied:
- **Model**: `Qwen/Qwen2.5-7B-Instruct-AWQ` statt `claude-sonnet-4-6`
- **Env**: `default` (kein externer API-Endpunkt)
- Trace-Baum, Tool-Calls, Token-Verbrauch — alles wird erfasst

## vLLM Konfiguration

| Parameter | Wert | Bedeutung |
|---|---|---|
| `--dtype auto` | AWQ-Quantisierung | Automatische Erkennung (INT4 für AWQ) |
| `--max-model-len 4096` | Kontextfenster | Begrenzt GPU-Memory für KV-Cache |
| `--gpu-memory-utilization 0.88` | VRAM-Nutzung | 88% der GPU für Modell + KV-Cache |
| `--enable-auto-tool-choice` | Tool-Calling | vLLM erkennt Tool-Calls automatisch |
| `--tool-call-parser hermes` | Parser-Format | Hermes-Format (Qwen-kompatibel) |

## Vergleich mit Block 5.4

| | Block 5.4 (Claude) | Block 5.5 (vLLM) |
|---|---|---|
| LLM-Backend | Anthropic API (extern) | vLLM im Cluster (intern) |
| Modell | Claude Sonnet 4.6 (>100B) | Qwen 2.5 7B AWQ |
| Code-Änderung | — | 5 Zeilen in `agent.py` |
| Datensouveränität | Prompts gehen nach extern | Alles bleibt im Cluster |
| Abhängigkeit | ANTHROPIC_API_KEY | GPU-Node im Cluster |
| Antwortqualität | Höher (größeres Modell) | Gut für strukturierte Tool-Aufgaben |
