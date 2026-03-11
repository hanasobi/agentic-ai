# Block 1.2 -- Tool Use

> **Context:** Second block in Phase 1 -- isolated experiment on tool use
> **Prerequisite:** Block 1.1 (What Is an Agent?)
> **Outcome:** Understanding the complete tool use flow with the Anthropic API

---

## Problem Statement

In Block 1.1 we learned that tool use is one of the four core components of an
AI agent. Without tools, an LLM can only generate text -- it cannot act.
But how does tool use work **concretely**? What happens between "LLM decides
to call a tool" and "LLM has the result"?

This block breaks the tool use flow down into six individual steps and makes each
step visible in the terminal.

---

## Concept: How Does an LLM Communicate with Tools?

Tool use is a **protocol** between your code and the LLM API. The LLM does not
execute tools itself -- it returns a structured tool call, and your
code is responsible for executing the function and sending the result
back.

### The 6-Step Flow

```
┌──────────────────────────────────────────────────────────────┐
│                    Tool Use Flow                              │
│                                                              │
│  1. DEFINE     – Define tools with name, description,        │
│                  JSON schema (sent with every call)           │
│       ↓                                                      │
│  2. LLM CALL   – Send user query + tool definitions          │
│       ↓                                                      │
│  3. PARSE      – Analyze response: check stop_reason         │
│                  "tool_use" → LLM wants to call a tool       │
│                  "end_turn" → LLM responds directly          │
│       ↓                                                      │
│  4. EXECUTE    – Call tool locally with the parameters        │
│                  from the LLM (your code, not the API)       │
│       ↓                                                      │
│  5. RETURN     – Send tool result as tool_result to LLM      │
│                  (with tool_use_id for mapping)              │
│       ↓                                                      │
│  6. ANSWER     – Second LLM call: LLM formulates             │
│                  final answer using the tool result           │
└──────────────────────────────────────────────────────────────┘
```

### Core Concepts

**Tool definition (JSON schema):** The LLM only sees the description and the
parameter schema of a tool -- not the code. The quality of tool usage
depends almost entirely on the tool description -- the LLM decides
solely based on name, description, and parameter schema.

Example from `tool_use_experiment.py` -- this is the contract the LLM sees:

```json
{
  "name": "adder",
  "description": "Adds two numbers a and b and returns the sum. Use this tool for additions.",
  "input_schema": {
    "type": "object",
    "properties": {
      "a": { "type": "number", "description": "The value of a, e.g. 42" },
      "b": { "type": "number", "description": "The value of b, e.g. 3" }
    },
    "required": ["a", "b"]
  }
}
```

In the code, the helper class `ToolRegistry` handles generating these
JSON definitions. It is an internal utility -- the actual contract
is the JSON schema sent as the `tools` parameter with every API call.

**stop_reason:** The API signals via `stop_reason` whether the LLM
wants to make a tool call (`"tool_use"`) or responds directly (`"end_turn"`).

**tool_use_id:** Each tool call has a unique ID. The tool result is
mapped to the original call via this ID.

**State (messages list):** The `messages` list is the minimal state of this
experiment. It contains the entire conversation history -- user query,
LLM response with tool call, tool result, final answer. In Block 1.3,
the same structure is used in the ReAct loop.

---

## Running

```bash
cd phase-1-fundamentals/block-2-tool-use
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-..."
python tool_use_experiment.py
```

The script outputs every step with all details: tool definitions,
API response, tool execution, final result.

---

## Result

The experiment shows:
- **Two LLM calls** for a tool interaction (first call decides the tool,
  second call formulates the answer with the result)
- The LLM selects the correct tool based on the description
  (calculator vs. adder)
- The `messages` list grows with each step -- that is the state

> See `tool_use_experiment.py` for the complete implementation.
> In [Block 1.3](../block-3-react-agent/) this flow is embedded in a loop
  that makes it an agent.
