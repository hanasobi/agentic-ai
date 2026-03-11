# Block 4.1: Observability & Tracing

## Was ist das?

LangSmith-Instrumentierung des Handoff-Agenten aus Phase 3 —
ohne eine einzige Code-Zeile im Agenten zu ändern.
Dazu ein Streamlit-Dashboard, das Run-Daten aus LangSmith visualisiert.

## Kernaussage

**LangSmith braucht keinen Code-Change am Agenten.**

Drei Umgebungsvariablen genügen:

```bash
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=ls__...
LANGSMITH_PROJECT=block-4-1-observability
```

Ab dann werden alle LangChain/LangGraph-Calls automatisch getracet —
jeder Node, jeder LLM-Call, jeder Tool-Call, mit Latenz und Token-Verbrauch.

![LangSmith Runs-Übersicht](images/langsmith-traces.png)

## Was LangSmith pro Run aufzeichnet

```
Run (Graph-Aufruf)
├── node:log_analyst
│   └── llm:claude-haiku
│       ├── input_tokens:  847
│       ├── output_tokens: 123
│       └── latency:       1.2s
├── node:runbook_agent
│   └── llm:claude-haiku
└── node:reporter
    └── llm:claude-haiku
```

![LangSmith Trace-Detail: Waterfall-View mit Nodes, Latenz und Tokens](images/langsmith-trace.png)

Zusätzlich: `run_name`, `metadata`, `tags` — über `RunnableConfig` beim
`graph.invoke()`-Aufruf gesetzt, ohne den Graphen selbst zu ändern.

## Setup

```bash
# .env aus .env.example erstellen und LangSmith-Key eintragen
cp .env.example .env

# Dependencies installieren
pip install -r requirements.txt
```

## Ausführung

```bash
# Agent laufen lassen (erzeugt Traces in LangSmith)
python main.py

# Dashboard starten
streamlit run dashboard.py
```

## Alternative: Langfuse (für sensible Daten / Phase 5)

LangSmith schickt alle Traces an LangChain-Server. Bei sensiblen Daten
(Kundendaten, Patientendaten, finanzielle Transaktionen) ist Langfuse die
bessere Wahl — self-hosted, DSGVO-konform, EU-Server möglich.

**Installation:**
```bash
pip install langfuse
```

**Code-Änderung in `main.py`** (statt LangSmith-Env-Vars):
```python
from langfuse.callback import CallbackHandler

langfuse_handler = CallbackHandler(
    public_key="lf_pk_...",
    secret_key="lf_sk_...",
    host="https://cloud.langfuse.com",  # oder self-hosted URL
)

graph.invoke(state, config={
    "callbacks": [langfuse_handler],
    "metadata": {...},
})
```

Der Agent selbst bleibt unverändert. Für Produktion: Langfuse via Helm Chart
auf Kubernetes deployen (offizielles Chart verfügbar).

## Alert-Grenzwerte (main.py)

```python
ALERT_MAX_STEPS    = 10   # Warnung wenn > 10 Nodes durchlaufen
ALERT_MAX_LLM_CALLS = 6   # Warnung wenn > 6 LLM-Calls
```

Alerts werden auf der Konsole ausgegeben. In Produktion:
Slack-Webhook, PagerDuty, oder LangSmith-eigene Alert-Rules.
Schwellenwerte aus Produktionsdaten ableiten (P95 der normalen Step-Anzahl),
nicht schätzen — sonst Alert Fatigue.

## Lesson Learned

**Token-Kosten potenzieren sich schnell.** Mehrere Nodes pro Run, wachsender
Context pro Step, mehrere Agenten im Swarm — was pro Run günstig wirkt
(<1 Cent), wird bei 1000 Runs/Tag schnell relevant. Token-Monitoring ist
direkt Kosten-Monitoring.

**Wer schaut auf welche Metriken?** ML-Engineer: Latenz pro Node,
Token-Verbrauch, Prompt-Regressions. Product Manager: Kosten pro gelöstem
Incident, End-to-End-Latenz. DevOps: Verfügbarkeit, P99-Latenz, Throughput.
Latenz interessiert alle drei — aus unterschiedlichen Gründen.

**Durchschnittswerte reichen nicht.** Ein Incident kann 3 Nodes durchlaufen,
ein anderes 8. Die Verteilung der Schrittanzahl ist eine eigenständige Metrik —
sie zeigt, ob der Agent konsistent arbeitet oder ob Ausreißer auf Probleme
hindeuten.
