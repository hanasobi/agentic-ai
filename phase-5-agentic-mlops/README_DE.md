# Phase 5: Agentic MLOps

> **Kontext:** Fünfte Phase im Lernpfad "Agentic AI — Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die Agenten in bestehende MLOps-Infrastruktur integrieren wollen
> **Voraussetzung:** Phase 4 (Production Engineering)

---

## Problemstellung

In den Phasen 1–4 haben wir gelernt, wie man Agenten entwirft, implementiert
und produktionsreif betreibt. Jetzt wenden wir das Gelernte auf ein konkretes
MLOps-Beispiel an: ein Agent, der direkt auf MLflow zugreift — Experimente
vergleichen, Modell-Deployments prüfen, Alias-Strategien abfragen — ohne
UI-Navigation oder manuelle API-Calls.

Dabei gehen wir zwei Schritte weiter: (a) Deployment im Kubernetes-Cluster,
damit das Team den Agenten nutzen kann, und (b) vollständig autarker Betrieb
mit Self-hosted LLM und Tracing — datensouverän, ohne externe Abhängigkeiten.

---

## Leitprinzip: MCP als Brücke zwischen Agent und Tool

Model Context Protocol (MCP) entkoppelt den Agenten von der Tool-Implementierung.
Der Agent weiß nicht, ob er MLflow, Jira oder Slack anspricht — er ruft
standardisierte Tools auf. Der MCP-Server übersetzt zwischen Agent und Backend.

> Ein Agent ist so nützlich wie die Tools, auf die er zugreifen kann.
> MCP standardisiert diesen Zugriff.

---

## Block 5.1 — MCP Server

**Verzeichnis:** [block-1-mlflow-mcp-server/](block-1-mlflow-mcp-server/)

### Das Problem

MLflow hat eine REST-API, aber ein LLM-Agent kann sie nicht direkt nutzen.
Er braucht typisierte Tools mit Beschreibungen, Parametern und Fehlerbehandlung.

### Die Lösung

Ein **FastMCP-Server** mit 8 Tools: 5 für Tracking (Experimente, Runs, Metriken)
und 3 für Model Registry (Aliases, Versionen). stdio-Transport für lokale Nutzung,
testbar über den MCP Inspector.

### Key Insight

stdio-Transport ist kein geteilter Server. Jeder Client startet seinen
eigenen Subprocess. Für den Cluster-Einsatz (Block 5.3) muss der MCP-Server
als eigenes Deployment mit SSE/HTTP-Transport laufen.

---

## Block 5.2 — ReAct Agent

**Verzeichnis:** [block-2-mlflow-agent/](block-2-mlflow-agent/)

### Das Problem

Die MCP-Tools existieren, aber es gibt keinen Agenten, der sie nutzt.
Der Schritt vom Tool-Provider zum interaktiven Analyse-System fehlt.

### Die Lösung

Ein **LangGraph ReAct-Agent** mit ToolNode und MemorySaver. Der Agent
entscheidet welche MLflow-Tools er braucht, ruft sie auf, interpretiert
die Ergebnisse und führt bei Bedarf Folgeanfragen durch.
Multi-Turn-Konversationen über `thread_id`.

### Key Insight

`ToolNode` übernimmt mehr als erwartet: Tool-Lookup, Argument-Übergabe,
Fehlerbehandlung, State-Update. Der Agent-Node entscheidet nur *was*
aufgerufen wird — ToolNode kümmert sich um das *wie*.

---

## Block 5.3 — Kubernetes Deployment

**Verzeichnis:** [block-3-deployment/](block-3-deployment/)

### Das Problem

Der Agent aus Block 5.2 läuft lokal im Terminal. Andere Engineers im Team
können ihn nicht nutzen. Sessions gehen bei Prozess-Ende verloren.

### Die Lösung

**FastAPI REST-Service** im Kubernetes-Cluster mit persistenten Sessions
(AsyncSqliteSaver auf EBS). Der MCP-Server läuft als stdio-Subprocess
im selben Pod.

### Key Insight

"Funktioniert lokal" und "funktioniert im Container" sind zwei verschiedene
Aussagen. Subprocesses erben Env-Vars nicht automatisch in Kubernetes —
`"env": {**os.environ}` ist nötig. StorageClass muss explizit gesetzt werden
wenn kein Default existiert.

---

## Block 5.4 — Tracing mit Langfuse

**Verzeichnis:** [block-4-tracing/](block-4-tracing/)

### Das Problem

Der Agent läuft im Cluster, aber wir sehen nicht was passiert.
Wie viele Tool-Calls pro Request? Welche Latenz? Welche Kosten?

### Die Lösung

**Langfuse** (self-hosted) als Tracing-Backend. Integration über das
LangChain Callback-Pattern — zwei Zeilen Code, kein Node und kein Prompt
geändert. Deployment via ArgoCD (GitOps).

### Key Insights

**Callback-Pattern:** Tracing ist ein Cross-Cutting Concern. Der
`CallbackHandler` lauscht auf Lifecycle-Events (LLM-Call Start/Ende,
Tool-Call Start/Ende) und extrahiert Daten — orthogonal zur Geschäftslogik.

**Parallele Tool-Calls sichtbar:** Claude gibt mehrere `tool_use`-Blöcke
in einer Response zurück. Im Trace: ein `agent`-Span mit 6 parallelen
`tool`-Spans — statt 6 sequentieller Zyklen.

---

## Block 5.5 — Self-Hosted LLM

**Verzeichnis:** [block-5-self-hosted-llm/](block-5-self-hosted-llm/)

### Das Problem

Der Agent nutzt die Anthropic API — Prompts gehen nach extern,
jeder Call kostet Pay-per-Token, ein API-Key wird benötigt.

### Die Lösung

**vLLM** mit Qwen 2.5 7B (AWQ-quantisiert) als eigener Pod im Cluster.
`ChatAnthropic` → `ChatOpenAI` (vLLM ist OpenAI-kompatibel). Alles bleibt
cluster-intern — kein Traffic nach extern für LLM-Calls.

### Key Insight

Die Gesamtlaufzeit ist kürzer als mit Claude (15.6s vs 17.4s), weil
alle Calls (LLM, MLflow, Langfuse) cluster-intern bleiben. Parallele
Tool-Calls funktionieren auch mit Qwen — ermöglicht durch vLLMs
`--enable-auto-tool-choice` Flag.

---

## Die fünf Blöcke zusammen

```
MCP Server  →  ReAct Agent  →  Deployment  →  Tracing  →  Self-Hosted LLM
     ↓              ↓              ↓             ↓              ↓
  Tool-Zugang    Analyse-      Team-Zugang   Sichtbarkeit   Daten-
  zu MLflow      Logik         im Cluster    in Langfuse     souveränität
```

Jeder Block baut auf dem vorherigen auf. Am Ende steht ein vollständig
cluster-interner MLOps-Agent: eigenes LLM, eigenes Tracing, persistente
Sessions — ohne externe API-Abhängigkeiten.

## Lesson Learned

**MCP entkoppelt Agent von Backend.** Der Agent kennt keine MLflow-URLs,
keine API-Versionen, keine Authentifizierung. Der MCP-Server abstrahiert
das alles. Wenn sich die MLflow-API ändert, ändert sich nur der Server —
nicht der Agent.

**Von lokal bis Cluster in drei Schritten.** Block 5.2 (lokal) →
Block 5.3 (Kubernetes) → Block 5.4 (Tracing) — der Agent-Code bleibt
dabei nahezu unverändert. Separation of Concerns macht das möglich:
Fachlogik (Agent), Infrastruktur (Deployment), Observability (Tracing)
sind orthogonale Schichten.

**Self-hosted LLM ist ein Infrastruktur-Entscheid, kein Code-Entscheid.**
Der Wechsel von Claude zu Qwen/vLLM erfordert 5 Zeilen Code-Änderung.
Die eigentliche Arbeit liegt in der GPU-Infrastruktur: Node-Labels,
Tolerations, VRAM-Budgetierung, Modell-Download-Zeiten.

---

## Quellen & Weiterführendes

- **Model Context Protocol:** https://modelcontextprotocol.io — Spezifikation und SDKs
- **LangGraph Docs:** https://langchain-ai.github.io/langgraph/ — StateGraph, ToolNode, Checkpointing
- **vLLM:** https://docs.vllm.ai — OpenAI-kompatibles Serving für Open-Source-Modelle
- **Langfuse:** https://langfuse.com — Self-hosted LLM Observability
- **ArgoCD:** https://argo-cd.readthedocs.io — GitOps für Kubernetes
