# Block 1.3 -- Building an Agent (ReAct Loop)

> **Context:** Third block in Phase 1 -- from the tool use experiment to a complete agent
> **Prerequisite:** Block 1.2 (Tool Use)
> **Outcome:** A working ReAct agent, built from scratch without a framework

---

## Problem Statement

In Block 1.2 we examined the tool use flow in isolation: one LLM call,
one tool call, one answer. But what if the task requires **multiple steps**?
What if the LLM first needs to look something up on Wikipedia and then
calculate with the result?

For that we need a **loop** -- the ReAct loop. It turns a one-off
tool use call into an agent that autonomously decides
when it is done.

---

## Concept: From Tool Use to Agent

The difference between Block 1.2 and Block 1.3 is a single thing:
**the loop**.

```
Block 1.2 (Tool Use):    Query → LLM → Tool → LLM → Answer
                          (once, fixed)

Block 1.3 (ReAct Agent):  Query → [LLM → Tool → Observe] ↻ → Answer
                          (repeated, until LLM decides: done)
```

### The ReAct Loop as Pseudocode

```python
for step in range(max_steps):

    response = query_llm(system_prompt, messages, tools)

    if stop_reason == "end_turn":
        return answer

    if stop_reason == "tool_use":
        extract_tool_call_from_response
        execute_tool_with_parameters
        add_result_to_messages
```

The termination condition is critical: the LLM decides on its own when it
is done (`stop_reason == "end_turn"`). The `max_steps` parameter is a
guardrail against infinite loops.

---

## State: Intentionally Simple

The state of this agent is a Python list:

```python
messages: list[dict]    # Conversation history (functionally necessary)
steps: list[AgentStep]  # Logging of steps (only for transparency, not functionally necessary)
```

This is the simplest possible state implementation -- and entirely
sufficient for a single agent without persistence.

In **Phase 2 (LangGraph)** the state becomes a typed schema:

| Phase 1 | Phase 2 (LangGraph) |
|---|---|
| `messages: list[dict]` | `TypedDict` with `Annotated` fields |
| In memory (gone on restart) | Checkpointing (SQLite, PostgreSQL) |
| No validation | Schema validation at runtime |
| One thread | Multiple threads (sessions) |

---

## Architecture

```
┌──────────────────────────────────────────────────┐
│  main.py                                          │
│    Creates Client + ToolRegistry                  │
│    Calls agent.run()                              │
│                                                   │
│  agent.py                                         │
│    ReActAgent: the loop                           │
│    SYSTEM_PROMPT: specialization                  │
│    Uses ToolRegistry from models.py               │
│                                                   │
│  tools.py                                         │
│    calculator(): Mathematical expressions         │
│    wikipedia_search(): German Wikipedia           │
│    create_tool_registry(): Factory                │
│                                                   │
│  models.py                                        │
│    ToolCall, ToolResult, ToolRegistry             │
│    AgentStep (only logging, not functionally necessary)│
└──────────────────────────────────────────────────┘
```

---

## Insights from the Implementation

**Latency and costs grow with each loop step.** With every LLM call,
the entire `messages` list is sent as input. With each tool call it
grows -- more steps mean more input tokens. This makes the loop the most
expensive part of the agent. In production, guardrails like `max_steps` are not optional.

**Errors are handled in the tool, not in the agent.** When a tool fails
(e.g., Wikipedia page not found), the tool returns an error text as an
observation. The LLM then decides on its own how to react -- retry,
different tool, or answer with what it has. The agent loop remains
unaffected.

**What should a framework take care of?** This agent is built from scratch.
The parts worth abstracting:
- Loop mechanics (LLM call -> tool execution -> observe -> repeat)
- State management with persistence (checkpointing)
- Streaming (displaying partial results live)
- Provider agnosticism (not tied to a single LLM API)

> These are exactly the points LangGraph addresses in [Phase 2](../../phase-2-frameworks/).

---

## Running

```bash
cd phase-1-fundamentals/block-3-react-agent
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-..."
python main.py
```

### Tests

```bash
python -m pytest test_react_agent.py -v
```

---

## Result

The agent can solve multi-step tasks:

1. **Simple calculation:** "What is 42 * 17?" -> 1 tool call (calculator)
2. **Knowledge query:** "Who invented Python?" -> 1 tool call (wikipedia)
3. **Multi-step:** "In what year was Python created, and how old is
   the language?" -> Wikipedia lookup -> Calculator -> Answer

> See `agent.py` for the complete implementation.
> In [Phase 2](../../phase-2-frameworks/) this agent is migrated to LangGraph
  -- with TypedDict state, conditional edges, and checkpointing.
