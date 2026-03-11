# Phase 4: Production Engineering for Agents

> **Context:** Fourth phase in the learning path "Agentic AI -- From Concept to Production"
> **Target audience:** ML/MLOps engineers who want to make an agent production-ready
> **Prerequisite:** Phase 3 (Multi-agent system with LangGraph and handoff evaluation)

---

## Problem Statement

In Phase 3, we built a working SRE agent: LangGraph graph,
supervisor/handoff pattern, initial evaluation. But "works on my laptop"
is not a production standard.

What is missing to truly bring an agent to production?

1. **Visibility:** What happens *inside* the agent at runtime?
2. **Quality assurance:** Does the agent degrade after a prompt update?
3. **Safety:** What happens if an attacker manipulates inputs or the agent enters an infinite loop?
4. **Deployment:** How do you expose the agent as a service for other systems?

These four questions correspond to the four blocks of this phase.

---

## Guiding Principle: Don't Build Inside the Agent -- Build Around It

Phase 4 does **not** change the agent itself. LangSmith works via
environment variables. `GuardrailSuite` wraps `graph.invoke()` from the outside.
FastAPI calls the agent as a function without knowing its internals.

> The more you have to change the agent itself to make it production-ready,
> the worse the architecture.

This is the agent equivalent of **Separation of Concerns**: business logic (agent)
and operational logic (tracing, guardrails, deployment) belong in separate layers.

---

## Block 4.1 -- Observability

**Directory:** [block-1-observability/](block-1-observability/)

### The Problem

An LLM agent has a variable number of steps. Unlike an ML model
(input -> prediction), an agent may need 2 or 20 LLM calls -- depending on the task.
Standard monitoring metrics (latency, error rate) fall short: you can see that
a run took 45 seconds, but not *why* or *which step* was the bottleneck.

### The Solution

**LangSmith tracing** instruments the agent without code changes -- exclusively
via environment variables. Each `graph.invoke()` call becomes a **trace**
(= root run), each node becomes a subordinate **run** with type "chain".

```
Trace (graph.invoke)
  ├── Run: log_analyst       (chain) → Input: State, Output: log_analysis
  ├── Run: run_book_agent    (chain) → Input: State, Output: runbook
  └── Run: reporter          (chain) → Input: State, Output: report
```

Each run contains: input/output state, latency, token count, model ID.

### Key Insight

The most expensive node is not the first, but the last: it receives the
accumulated context of all previous steps as input. Token costs grow
with the depth of the agent.

**Comparison with ML Monitoring:**

| ML System | Agent |
|-----------|-------|
| Fixed pipeline -> consistent metrics | Variable step count -> metrics per run |
| Latency = inference time | Latency = sum of all LLM calls + tool executions |
| Error = prediction outside range | Error = wrong node path, hallucination |
| Drift detection on features | Quality drift on agent outputs |

---

## Block 4.2 -- Evaluation & Testing

**Directory:** [block-2-evaluation/](block-2-evaluation/)

### The Problem

How do you determine whether a prompt change makes the agent better or worse?
"Manual testing" doesn't scale. And LLM outputs are non-deterministic --
the same input yields slightly different outputs.

### The Solution

An **evaluation framework** with four dimensions:

| Dimension | Metric | Deterministic? |
|-----------|--------|-----------------|
| Task Success | Correct error category (oom/timeout/unknown) | Yes |
| Tool Selection | Runbook keywords in output | Yes |
| Response Quality | LLM-as-Judge (score 1-5) | No |
| Efficiency | Steps + LLM calls | Yes |

**Regression Testing:** `baseline.json` stores the results of a known-good
agent. `diff_baseline()` detects quality drops >= 1 point and raises an alarm.

### Key Insights

**LLM-as-Judge is not suitable for CI/CD.** It is non-deterministic --
the same output can score 4/5 today and 3/5 tomorrow. Only rule-based metrics
(correct category, runbook keywords) are suitable as hard gates.

**Eval versioning is the hardest problem.** A baseline is only
comparable to a new evaluation if the judge model, prompt hash,
test set hash, and agent commit SHA are identical. If any of these dimensions
is missing, the comparison is worthless.

---

## Block 4.3 -- Guardrails & Safety

**Directory:** [block-3-guardrails/](block-3-guardrails/)

### The Problem

Agents can actively cause harm -- through tool calls, deployments,
database writes. A traditional ML model makes wrong predictions;
an agent can execute wrong *actions*. This makes guardrails existential.

### The Solution

`GuardrailSuite` wraps `graph.invoke()` with five layers:

```
1. Input Check:     Prompt injection detection (regex, before agent start)
2. HITL:            Human-in-the-loop gate for critical keywords
3. Circuit Breaker: LangChain callback counts node repetitions (mid-run)
4. Budget:          recursion_limit prevents infinite loops (mid-run)
5. Output Check:    Pydantic validation of the final state
```

### Key Insights

**Must Have vs. Nice to Have:**
- *Must Have:* Circuit breaker (infinite loops = uncontrolled cost explosion),
  injection detection (for every external input), output validation (protects
  downstream systems).
- *Nice to Have:* Post-run budget limiter (is a quality gate, not a cost brake --
  the money has already been spent), HITL (only useful for destructive actions).

**Indirect prompt injection** is more insidious than direct injection: the attacker
does not control the user input, but data that the agent processes --
log files, web pages, database entries.

**Defense in Depth:** No single guardrail is sufficient. Circuit breaker detects loops
(many cheap calls), token budget detects expensive individual steps -- they are complementary.

---

## Block 4.4 -- Deployment & Operations

**Directory:** [block-4-deployment/](block-4-deployment/)

### The Problem

An agent is a Python function -- not a service. Other systems cannot
call it. And an agent run takes 10-30 seconds: too long for a synchronous
HTTP response.

### The Solution

**FastAPI REST service** with an async job pattern:

```
POST /incidents        → 202 Accepted, returns job_id (immediately)
GET  /incidents/{id}   → Job status: pending → running → completed/failed
GET  /health           → Liveness check for load balancer
```

The agent runs synchronously (LangGraph/LLM calls block the thread), but is
offloaded to a thread pool via `run_in_executor()`. The FastAPI event loop
remains free and can serve other requests during the agent run.

**The compiled LangGraph graph is stateless** -- it can be shared as a singleton.
Parallel runs are possible because each `graph.invoke(state)` call
gets its own state dict. Analogy: a Flask view function is also
a singleton, yet serves thousands of requests simultaneously.

### What Is Missing for Production Readiness

| Feature | Demo | Production |
|---------|------|------------|
| Authentication | None | API key / OAuth |
| Job store | In-memory dict | Redis |
| Worker | asyncio.create_task | Celery |
| Job persistence | Lost on restart | Redis / DB |
| Rate limiting | None | Nginx / API gateway |

---

## The Four Blocks Together

```
Observability  →  Evaluation  →  Guardrails  →  Deployment
     ↓                ↓               ↓               ↓
  See what         Measure if      Protect         Expose
  happens          it's good       from harm       as service
```

They are not sequential, but **simultaneously necessary**. An agent
without tracing is a black box. An agent without evaluation drifts unnoticed.
An agent without guardrails is a security risk. An agent without deployment
is not a service.

## Lesson Learned

**Order in practice: evaluation first.** Not tracing, not
guardrails -- evaluation first, to get direct quality feedback.
Building guardrails around a broken agent is a waste. Then
guardrails as a prerequisite for production. Deployment follows only when
quality and safety are ensured. Tracing can come last --
it provides visibility into the *how*, while evaluation answers the *whether*.

---

## Sources & Further Reading

- **Anthropic: "Building effective agents"** -- Foundation for agent design principles
- **LangSmith Docs:** https://docs.smith.langchain.com -- Tracing & Observability
- **FastAPI Docs:** https://fastapi.tiangolo.com -- Async patterns, lifespan
- **OWASP LLM Top 10:** https://owasp.org/www-project-top-10-for-large-language-model-applications
  -- Prompt injection, insecure output handling, and other LLM-specific risks
