# Phase 3: Multi-Agent Systems

> **Context:** Third phase in the learning path "Agentic AI -- From Concept to Production"
> **Target audience:** ML/MLOps engineers who want to understand when multiple agents are better than one
> **Prerequisite:** Phase 2 (LangGraph, MCP, Multi-Tool Agent)

---

## Problem Statement

In Phase 2, we built individual agents -- with LangGraph as the foundation,
MCP as the tool standard, and various tool sources in a single graph. Now
the next question arises: When is a single agent no longer enough?

A single agent can have all tools and make all decisions.
But the more complex the task, the more flexibility and
controllability compete with each other. Phase 3 answers: When do you need multiple specialized
agents -- and how do you coordinate them?

---

## Guiding Principle: Specialization Through Composition

Multiple agents don't solve the same problem as a single agent, just better.
They solve a different problem: **Tasks that are complex enough to justify their own
LLM calls, tools, and state -- and that can be clearly delineated.**

> The supervisor orchestrates agents, not tools. That is the
> crucial difference from Pattern B.

---

## Block 3.1 -- Supervisor Agent

**Directory:** [block-1-supervisor-agent/](block-1-supervisor-agent/)

### The Problem

How do you coordinate multiple specialized agents? Who decides which
agent goes next -- and how do you prevent sub-agents from calling
each other?

### The Solution

The **supervisor pattern** separates routing and execution. A central
routing LLM (the supervisor) decides after each sub-agent who goes
next. Sub-agents never indicate themselves who should be called next
-- that is separation of concerns.

```
START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → FINISH
                          ↑ Control flow always returns to the supervisor
```

Each sub-agent is an independently compiled graph -- with its own
LLM call, its own state, and its own tools. This distinguishes Pattern C
(Supervisor) from Pattern B (Single Agent with a central ToolNode).

### Key Insights

**Structured output makes routing safe.** `Literal["log_analyst",
"runbook_agent", "FINISH"]` strictly limits the possible routing values --
the LLM cannot return an invalid value.

**Supervisor overhead comes at a cost.** Four LLM calls just for routing in
a workflow that almost always follows the same sequence. A pipeline
(Pattern A) would be more efficient. The supervisor is only worthwhile when the
sequence is truly situational and context-dependent.

| Pattern | Routing Decision | Who Decides | Transparency |
|---------|------------------|-------------|--------------|
| Handoff | Graph edges (fixed) | Developer | High |
| Supervisor (C) | LLM routing | Central supervisor | Medium |
| Single Agent (B) | LLM internal | One LLM | Low |
| Swarm | Tool calls | Each agent itself | Low |

---

## Block 3.2 -- Handoff & Evaluation

**Directory:** [block-2-handoff-evaluation/](block-2-handoff-evaluation/)

### The Problem

What if the sequence of sub-agents is known at design time?
Then you don't need a routing LLM -- fixed graph edges are sufficient. And how
do you measure whether one pattern is better than another?

### The Solution

The **handoff pattern** is supervisor without a routing LLM: fixed graph edges,
no central routing, three LLM calls instead of five. Deterministic, cheap --
but any deviation from the happy path must be encoded in the graph edges.

An **evaluation framework** compares Handoff, Pattern B (Single Agent),
and C (Supervisor) on 10 test cases with rule-based checks and
LLM-as-Judge.

**Swarm** (not implemented) takes it one step further: agents hand over
control themselves via `transfer_to_X` tool calls. Routing emerges from
individual decisions -- more powerful than Handoff, but harder to debug than
Supervisor.

### Key Insights

**Structured output prevents hallucination in pipelines.** Block 3.1 showed
that free LLM output hallucinates (invented PR numbers, non-existent
commands). With `with_structured_output(PydanticModel)`, the LLM can only
fill in what the schema allows. This is especially critical in pipelines, where the
output of one agent is the input of the next -- errors propagate.

**LLM-as-Judge and regex are complementary.** Rule-based checks are
deterministic and CI/CD-compatible. The LLM judge evaluates what regex cannot:
factual correctness and actionability of the measures.

---

## The Two Blocks Together

```
Block 3.1: Supervisor Pattern          Block 3.2: Handoff & Evaluation
────────────────────────────           ────────────────────────────────
Central routing LLM            ←→     No routing LLM (fixed edges)
LLM decides the sequence       ←→     Developer decides the sequence
Overhead: more LLM calls       ←→     More efficient: fewer LLM calls
Situational, context-dependent ←→     Deterministic, auditable
```

No pattern always wins. The choice depends on whether the sequence of
steps is known at design time -- and whether flexibility justifies the
additional effort.

---

## When Multi-Agent Instead of Single Agent?

1. **Sub-tasks are complex enough** for their own LLM calls, tools, and state
2. **Clear delineation** between roles is possible
3. **Specialization** reduces context per agent (less hallucination)
4. **Parallelization** is possible (agents can run independently)

If none of these apply: a single agent with more tools is simpler, cheaper,
and easier to debug.

---

## References & Further Reading

- **LangGraph Multi-Agent Docs:** https://langchain-ai.github.io/langgraph/concepts/multi_agent/
- **langgraph-swarm:** https://github.com/langchain-ai/langgraph-swarm -- Swarm pattern with tool-call routing
- **Anthropic: "Building effective agents"** -- When to use supervisor, when pipeline, when simple agent
