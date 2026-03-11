# Block 4.1: Observability & Tracing

## What Is This?

LangSmith instrumentation of the handoff agent from Phase 3 --
without changing a single line of code in the agent.
Plus a Streamlit dashboard that visualizes run data from LangSmith.

## Core Message

**LangSmith requires no code change to the agent.**

Three environment variables are sufficient:

```bash
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=ls__...
LANGSMITH_PROJECT=block-4-1-observability
```

From that point on, all LangChain/LangGraph calls are automatically traced --
every node, every LLM call, every tool call, with latency and token usage.

![LangSmith Runs Overview](images/langsmith-traces.png)

## What LangSmith Records per Run

```
Run (graph invocation)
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

![LangSmith Trace Detail: Waterfall view with nodes, latency, and tokens](images/langsmith-trace.png)

Additionally: `run_name`, `metadata`, `tags` -- set via `RunnableConfig` in the
`graph.invoke()` call, without modifying the graph itself.

## Setup

```bash
# Create .env from .env.example and enter LangSmith key
cp .env.example .env

# Install dependencies
pip install -r requirements.txt
```

## Execution

```bash
# Run the agent (generates traces in LangSmith)
python main.py

# Start the dashboard
streamlit run dashboard.py
```

## Alternative: Langfuse (for Sensitive Data / Phase 5)

LangSmith sends all traces to LangChain servers. For sensitive data
(customer data, patient data, financial transactions), Langfuse is the
better choice -- self-hosted, GDPR-compliant, EU servers possible.

**Installation:**
```bash
pip install langfuse
```

**Code change in `main.py`** (instead of LangSmith env vars):
```python
from langfuse.callback import CallbackHandler

langfuse_handler = CallbackHandler(
    public_key="lf_pk_...",
    secret_key="lf_sk_...",
    host="https://cloud.langfuse.com",  # or self-hosted URL
)

graph.invoke(state, config={
    "callbacks": [langfuse_handler],
    "metadata": {...},
})
```

The agent itself remains unchanged. For production: deploy Langfuse via Helm chart
on Kubernetes (official chart available).

## Alert Thresholds (main.py)

```python
ALERT_MAX_STEPS    = 10   # Warning when > 10 nodes traversed
ALERT_MAX_LLM_CALLS = 6   # Warning when > 6 LLM calls
```

Alerts are printed to the console. In production:
Slack webhook, PagerDuty, or LangSmith's own alert rules.
Derive thresholds from production data (P95 of normal step count),
don't guess -- otherwise alert fatigue.

## Lesson Learned

**Token costs compound quickly.** Multiple nodes per run, growing
context per step, multiple agents in a swarm -- what seems cheap per run
(<1 cent) quickly becomes significant at 1000 runs/day. Token monitoring is
directly cost monitoring.

**Who looks at which metrics?** ML engineer: latency per node,
token usage, prompt regressions. Product manager: cost per resolved
incident, end-to-end latency. DevOps: availability, P99 latency, throughput.
Latency matters to all three -- for different reasons.

**Averages are not enough.** One incident may traverse 3 nodes,
another 8. The distribution of step counts is a metric in its own right --
it shows whether the agent works consistently or whether outliers indicate
problems.
