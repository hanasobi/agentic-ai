# Agentic AI — Vom Konzept zur Produktion

Ein strukturierter Lernpfad, der AI-Agenten von den Grundlagen bis zum
produktionsreifen Deployment im Kubernetes-Cluster abdeckt — mit lauffähigem
Code, Lessons Learned und Blog-Post-Ready Dokumentation.

---

## Lernpfad-Übersicht

| Phase | Thema | Blocks |
|-------|-------|--------|
| **Phase 1** | [Grundlagen](#phase-1--grundlagen) | 3 |
| **Phase 2** | [Abstraktionen](#phase-2--abstraktionen) | 3 |
| **Phase 3** | [Multi-Agent-Systeme](#phase-3--multi-agent-systeme) | 2 |
| **Phase 4** | [Production Engineering](#phase-4--production-engineering) | 4 |
| **Phase 5** | [Agentic MLOps](#phase-5--agentic-mlops) | 5 |

---

## Phase 1 — Grundlagen

**Kernfrage:** Was unterscheidet einen AI-Agenten von einer LLM-Pipeline?

| Block | Thema |
|-------|-------|
| 1.1 | Anatomie eines Agenten — Muster-Vergleich (ReAct, Planning, Reflection) |
| 1.2 | Tool Use — Isoliertes Experiment mit der Anthropic API |
| 1.3 | ReAct-Agent von Grund auf — Wikipedia + Taschenrechner |

**Schlüssel-Erkenntnis:** Frameworks abstrahieren die Mechanik — wer den
ReAct-Loop manuell gebaut hat, versteht was LangGraph unter der Haube tut.

[`phase-1-fundamentals/`](phase-1-fundamentals/)

---

## Phase 2 — Abstraktionen

**Kernfrage:** Der manuelle Agent aus Phase 1 skaliert nicht. Wie lösen
Frameworks State-Management, Checkpointing und Tool-Standardisierung?

| Block | Thema |
|-------|-------|
| 2.1 | LangGraph Grundlagen — StateGraph, Checkpointing, Fixer Graph (Pattern A) |
| 2.2 | MCP — Model Context Protocol, eigener MCP-Server mit FastMCP |
| 2.3 | Multi-Tool-Agent — LangGraph + MCP + Web-Suche (Pattern B: Single-Agent) |

**Schlüssel-Erkenntnis:** LangGraph löst State und Zyklen, MCP löst
Tool-Standardisierung — die Kombination ist der aktuelle Stand der Technik.

[`phase-2-frameworks/`](phase-2-frameworks/)

---

## Phase 3 — Multi-Agent-Systeme

**Kernfrage:** Wann lohnen sich mehrere spezialisierte Agenten — und wann
reicht einer?

| Block | Thema |
|-------|-------|
| 3.1 | Supervisor-Pattern (Pattern C) — SRE-Incident-Agent mit spezialisierten Sub-Agenten |
| 3.2 | Handoff und Evaluation — Supervisor vs. Handoff vs. Single-Agent mit echten Zahlen |

**Schlüssel-Erkenntnis:** Multi-Agent ist nicht automatisch besser. Die Evaluation
mit Task-Success, Kosten und Steps zeigt, wann sich die Komplexität lohnt.

[`phase-3-multi-agent/`](phase-3-multi-agent/)

---

## Phase 4 — Production Engineering

**Kernfrage:** "Funktioniert auf meinem Laptop" ist kein Produktionsstandard.
Was fehlt, um einen Agenten wirklich in Produktion zu bringen?

| Block | Thema |
|-------|-------|
| 4.1 | Observability — LangSmith Tracing, Token-Kosten, Step-Verteilung |
| 4.2 | Evaluation — Testsets, LLM-as-Judge, CI/CD-Integration |
| 4.3 | Guardrails — Budget-Limiter, Prompt Injection Detection, Circuit Breaker |
| 4.4 | Deployment — FastAPI REST-Service mit Docker Compose |

**Schlüssel-Erkenntnis:** Die Lücke zwischen Notebook und Produktion ist bei
Agenten noch größer als bei ML-Modellen — aber viele MLOps-Muster übertragen
sich direkt.

[`phase-4-production/`](phase-4-production/)

---

## Phase 5 — Agentic MLOps

**Kernfrage:** Wie wendet man das Gelernte auf ein reales MLOps-Szenario an —
und betreibt den Agenten vollständig autark im Cluster?

| Block | Thema |
|-------|-------|
| 5.1 | MCP Server — FastMCP-Server für MLflow (Tracking + Model Registry) |
| 5.2 | ReAct Agent — LangGraph-Agent mit ToolNode und MemorySaver |
| 5.3 | Kubernetes Deployment — FastAPI im Cluster, persistente Sessions |
| 5.4 | Tracing — Self-hosted Langfuse, Callback-Pattern, ArgoCD (GitOps) |
| 5.5 | Self-Hosted LLM — vLLM mit Qwen 2.5 7B, vollständig cluster-intern |

**Schlüssel-Erkenntnis:** Der Wechsel von Claude zu einem Self-hosted LLM
erfordert 5 Zeilen Code-Änderung. Die eigentliche Arbeit liegt in der
GPU-Infrastruktur.

[`phase-5-agentic-mlops/`](phase-5-agentic-mlops/)

---

## Repository-Struktur

```
agentic-ai/
├── phase-1-fundamentals/
│   ├── block-1-agent-anatomy/
│   ├── block-2-tool-use/
│   └── block-3-react-agent/
│
├── phase-2-frameworks/
│   ├── block-1-langgraph-basics/
│   ├── block-2-mcp-server/
│   └── block-3-multi-tool-agent/
│
├── phase-3-multi-agent/
│   ├── block-1-supervisor-agent/
│   └── block-2-handoff-evaluation/
│
├── phase-4-production/
│   ├── block-1-observability/
│   ├── block-2-evaluation/
│   ├── block-3-guardrails/
│   └── block-4-deployment/
│
└── phase-5-agentic-mlops/
    ├── block-1-mlflow-mcp-server/
    ├── block-2-mlflow-agent/
    ├── block-3-deployment/
    ├── block-4-tracing/
    └── block-5-self-hosted-llm/
```

Jeder Block enthält eine eigene README mit Setup-Anleitung, Code-Erklärung
und Lessons Learned.

---

## Tech-Stack

| Bereich | Tools |
|---------|-------|
| **LLM** | Anthropic Claude, Qwen 2.5 7B (vLLM) |
| **Orchestrierung** | LangGraph (StateGraph, ToolNode, Checkpointing) |
| **Tool-Integration** | MCP (Model Context Protocol), FastMCP |
| **Tracing** | LangSmith, Langfuse (self-hosted) |
| **Evaluation** | LangSmith Eval, LLM-as-Judge |
| **ML-Platform** | MLflow (Tracking + Model Registry) |
| **Deployment** | Docker, Kubernetes, ArgoCD (GitOps) |
| **API** | FastAPI |

---

## Quellen

- [Anthropic: Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)
- [Lilian Weng: LLM Powered Autonomous Agents](https://lilianweng.github.io/posts/2023-06-23-agent/)
- [LangGraph Dokumentation](https://langchain-ai.github.io/langgraph/)
- [MCP Spezifikation](https://modelcontextprotocol.io)
- [vLLM Dokumentation](https://docs.vllm.ai)
- [Langfuse](https://langfuse.com)

---

## Lizenz

MIT
