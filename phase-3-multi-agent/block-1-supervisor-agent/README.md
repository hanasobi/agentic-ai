# Block 3.1: Supervisor Agent

## Problem Statement

In Phase 2, we built individual agents. Now the question is:
When do you need multiple specialized agents -- and how do you coordinate them?
This block implements the supervisor pattern using a
DevOps incident response system as an example.

## LangGraph Patterns Overview

One of the most important architectural decisions when building LangGraph agents:

| Pattern | Structure | State | Routing | Use Case |
|---------|-----------|-------|---------|----------|
| **A: Fixed Graph** | Nodes + Edges | Explicit | Wired in the graph | Known workflows |
| **B: Single Agent** | bind_tools + ToolNode | Message history | LLM decides dynamically | Open-ended research tasks |
| **C: Supervisor** | Supervisor + sub-graphs | Explicit | Supervisor LLM | Specialized sub-agents |

**Pattern A** is the simplest and most deterministic -- but rigid.
**Pattern B** is the most flexible -- but the least controllable.
**Pattern C** balances flexibility and structure through explicit delegation.

This list is not exhaustive -- additional patterns will be added.

### When to Use Which Pattern?

**Rule of thumb:**
1. Is the sequence of steps always the same? → Pattern A (Pipeline)
2. Are the steps situational, sub-tasks simple? → Pattern B
3. Are the steps situational, sub-tasks complex? → Pattern C (Supervisor)

The decisive criterion: when the sequence is not known in advance
and must be decided situationally based on unstructured data,
the supervisor is the right pattern.

## Concept: Supervisor Pattern

### Architecture

```
                    ┌─────────────────────────────────┐
                    │         Supervisor Graph         │
                    │                                  │
         Incident   │  ┌──────────┐                   │
    ────────────────►  │Supervisor│ (LLM Routing)      │
                    │  └────┬─────┘                   │
                    │       │ conditional edges         │
                    │  ┌────▼──────────────────────┐  │
                    │  │  log_analyst  │ runbook    │  │
                    │  │  (Sub-Graph)  │ (Sub-Graph)│  │
                    │  │               │ reporter   │  │
                    │  └───────────────┴────────────┘  │
                    │       │ back to Supervisor       │
                    └───────┼─────────────────────────┘
                            │
                         Report
```

### Workflow

```
START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → supervisor → FINISH
```

The supervisor decides after each sub-agent what happens next.
Sub-agents never indicate themselves who they call next -- that is
the supervisor's job (separation of concerns).

### Feedback Loop

```
START → supervisor → log_analyst (file not found) → supervisor → FINISH
```

If the log analyst cannot find the log file, it signals this to the supervisor
via a `feedback` field. The supervisor aborts cleanly instead of crashing.

**Important:** This is an error abort, not a true iterative loop.
A true feedback loop would run the agent multiple times:
`reporter → supervisor → "incomplete" → log_analyst (again) → ...`

## Implementation

### Key Technical Concepts

**1. Sub-Agents as Nodes (Not as Tools)**

```python
builder.add_node("log_analyst", create_log_analyst())  # compiled sub-graph
```

Each sub-agent is an independently compiled graph. In contrast to
Pattern B where `bind_tools + ToolNode` is used:

- `bind_tools` → tells the LLM which tools exist (description)
- `ToolNode` → actually executes tool calls
- Sub-graph as node → complete agent with its own logic

**2. Structured Output for Safe Routing**

```python
class SupervisorDecision(BaseModel):
    next: Literal["log_analyst", "runbook_agent", "reporter", "FINISH"]
    reason: str

decision = llm.with_structured_output(SupervisorDecision).invoke(...)
```

`Literal` strictly limits the possible values -- the LLM cannot return an invalid
routing value. Without Pydantic, you would have to validate yourself.

**3. The Supervisor is Conceptually the Router**

The supervisor node makes the decision, the conditional edge routes accordingly.
This is a LangGraph convention: decision and routing are always separate.

```python
def route(state: IncidentState) -> str:
    return state["next"]  # just a pass-through, the node makes the decision

builder.add_conditional_edges("supervisor", route, {...})
```

**4. Explicit State vs. Message History**

Explicit state is the right choice here -- even though the supervisor routes dynamically:

```python
class IncidentState(TypedDict):
    log_analysis: str    # comes from the log analyst
    runbook: str         # comes from the runbook agent
    report: str          # comes from the reporter
```

The fields are known before the first agent runs. The supervisor checks
`state.get('log_analysis')` instead of parsing the conversation history.

**Rule of thumb for state choice:**
- Message history → when state is unstructured and grows dynamically (research)
- Explicit state → when fields are known, regardless of whether the graph is fixed or dynamic

## Known Weaknesses of This Implementation

### Hallucination in the Reporter

The reporter receives free text and hallucinates:
- Invented code examples that are not in the logs
- Specific numbers that do not come from the sources
- PR numbers, sign-off tables that do not exist

**Solution:** `with_structured_output` for all sub-agents:

```python
# Log Analyst
class LogAnalysis(BaseModel):
    category: Literal["oom", "timeout", "unknown"]
    severity: Literal["critical", "high", "medium", "low"]
    patterns: list[str]
    summary: str

# Runbook Agent
class RunbookResult(BaseModel):
    sofortmassnahmen: list[str]
    befehle: list[str]
    naechste_schritte: list[str]
```

When each agent only returns validated, structured outputs, the
reporter can only work with those -- hallucination is structurally impossible.

### Supervisor Overhead

4 LLM calls for the supervisor in a workflow that actually always
follows the same sequence. A pipeline (Pattern A) would be more efficient here.
The supervisor makes sense when the sequence is truly situational.

## Use Cases

For critical workflows (compliance, finance, incident response with
binding measures), deterministic orchestrators are the safer
choice. Use agents where flexibility justifies the additional effort --
and where the quality of the output can be sufficiently ensured.

## Lessons Learned

**The supervisor orchestrates agents, not tools.** The crucial difference
from Pattern B (Single Agent): In Pattern B, there is a central ToolNode
that handles all tool calls. With the supervisor, each sub-agent is a fully
compiled graph with its own LLM call, its own state, and its own tools. The
supervisor only decides who to call next -- execution is
completely delegated.

**The supervisor is a pure router.** It does not execute tasks, it only makes
routing decisions. After each sub-agent, the control flow returns to the
supervisor -- the sub-agent never signals itself who goes next.
That is separation of concerns: routing is the supervisor's job, execution
is the sub-agents' job.

**Structured output makes routing safe.** With `Literal["log_analyst",
"runbook_agent", "reporter", "FINISH"]`, the LLM cannot return an invalid
routing value -- runtime validation is structurally guaranteed.
This replaces fragile string parsing on LLM outputs.

**Supervisor overhead comes at a cost.** Four LLM calls just for routing, even though
the workflow in this example almost always follows the same sequence. A
pipeline (Pattern A) would be more efficient here. The supervisor is only worthwhile when
the sequence of sub-agents is truly situational and context-dependent --
not when you just want to demonstrate the supervisor pattern.

**Non-deterministic routing fundamentally complicates debugging.** In contrast
to deterministic orchestrators (Airflow, Prefect), a supervisor can
route differently given the same input. This makes reproducibility difficult --
both for testing and for incident analysis. Tracing (Phase 4/5) becomes
a requirement, not an option.

## Setup

```bash
pip install -r requirements.txt
# Set ANTHROPIC_API_KEY in .env
```

## Execution

```bash
python main.py
```

## File Structure

```
block-1-supervisor-agent/
  state.py              # IncidentState (shared)
  agents/
    supervisor.py       # Supervisor graph + routing
    log_analyst.py      # Log analysis sub-graph
    runbook_agent.py    # Runbook lookup sub-graph
    reporter.py         # Report generation sub-graph
  main.py               # Entry point
  simulation/
    logs/app.log        # Simulated OOM logs
    runbooks/oom.md     # OOM runbook
    runbooks/timeout.md # Timeout runbook
  requirements.txt
  README.md
```
