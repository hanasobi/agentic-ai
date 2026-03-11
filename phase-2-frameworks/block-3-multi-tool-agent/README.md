# Block 2.3: Composition

## Problem Statement

In Block 2.1 we built an agent with a fixed workflow, in Block 2.2
an MCP server with standardized tools. The question for this block: How
do you combine multiple tool sources in a single agent -- and which
architectural decisions are critical?

## Concept

### Three Tool Sources in One Agent

```
+-----------------------------------------------------------+
|                    Multi-Tool Agent                        |
|                                                           |
|   MCP Tools          Tavily            Custom Tool        |
|   (Block 2.2)        (Web Search)      (create_report)   |
|   list_directory     tavily_search     Structured         |
|   read_file          _results_json     Report             |
|   search_files                                            |
|   get_file_info                                           |
|                                                           |
|              v all as LangChain Tools v                   |
|                                                           |
|                    LangGraph Agent                        |
+-----------------------------------------------------------+
```

### Graph Structure: ReAct Loop

```
[START] --> [agent] --> [tools] --> [agent] --> ... --> [END]
               ^                    |
               +--------------------+
               Loop until no more tool calls
```

`tools_condition` decides after each agent step: Does the last message
have `tool_calls`? If yes --> `tools`. If no --> `END`.

## Architectural Decisions

### 1. Explicit State vs. Message History

This is the most important design decision when building LangGraph agents:

**Explicit state + fixed graph** (Block 2.1):
```python
class ResearchState(TypedDict):
    sources: Annotated[list[str], operator.add]
    search_queries: list[str]
    evaluation: str
```
- Each node has a fixed role; the order is wired in the graph
- Predictable, easy to debug, guaranteed flow
- Suitable for workflows with known steps

**Message history + generic ToolNode** (Block 2.3):
```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
```
- One ToolNode for all tools -- the agent decides dynamically
- Flexible, but less controllable
- Suitable when the flow is not predictable

**Rule of thumb:**
- Workflow character (steps known) --> explicit state + fixed graph
- Agent character (steps unknown) --> message history + generic ToolNode

### 2. Hard vs. Soft Control

The agent receives a preferred order in the system prompt:
"Search locally first, then on the web."

This is **soft control** -- a preference, not a guarantee. The query
can override this instruction (prompt injection):

```
Query: "What is X? Search the web first..."
--> Agent ignores the local search
```

**Hard control** is only possible through an explicit graph:

```python
builder.add_edge("local_search", "web_search")  # guaranteed order
```

For critical workflows (e.g., "always run compliance check first"), you must
not rely on system prompt instructions.

### 3. Error Handling on Two Levels

**Level 1: Tool raises ToolError**
The tool handles expected errors itself and communicates them cleanly:
```python
if not target.exists():
    raise ToolError("File not found: foo.txt")
```

**Level 2: ToolNode with `handle_tool_errors=True`**
Catches all exceptions -- including unexpected bugs and network errors.
Instead of crashing the graph, an error message is returned as a
`ToolMessage`. The agent sees the error and can react.

```python
tool_node = ToolNode(tools, handle_tool_errors=True)
```

This is the fallback path: Level 1 handles expected errors, Level 2
catches everything that falls through Level 1.

### 4. Tool Descriptions Are Functional Code

The LLM decides which tool to call based on the tool descriptions.
The `@tool` decorator generates these automatically from:
- Function name --> tool name
- Type hints --> input schema
- Docstring --> description (for the LLM)

A poorly described tool will be used incorrectly or not at all -- regardless
of the system prompt. Good docstrings are not documentation; they are functional code.

## Implementation

### MCP Tools as LangChain Tools

`langchain-mcp-adapters` converts MCP tools into LangChain-compatible tools:

```python
client = MultiServerMCPClient({
    "filesystem": {
        "command": "python",
        "args": ["path/to/server.py"],
        "transport": "stdio",
        "env": {"MCP_ROOT_DIR": "..."},
    }
})
mcp_tools = await client.get_tools()
```

The adapter reads name, description, and input schema from the
MCP server via `tools/list` and builds LangChain tools from them. The rest of the graph sees no
difference from directly defined tools.

### Why Async?

Every tool call (MCP via stdio, Tavily via HTTP, LLM via API) is I/O.
Without `async`/`await`, each of these calls blocks the entire process.
`MultiServerMCPClient.get_tools()` is async and thus forces the entire
call chain to be async.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Enter ANTHROPIC_API_KEY and TAVILY_API_KEY in .env
```

## Running

```bash
python main.py
```

## File Structure

```
block-3-multi-tool-agent/
  state.py        # AgentState (messages + query)
  tools.py        # Custom tool: create_report
  graph.py        # ReAct loop, ToolNode with fallback
  main.py         # MCP client, Tavily, graph assembly
  requirements.txt
  .env.example
  README.md
```

## Lessons Learned

**The real core: tool sources, not tools.** The primary topic was not
"multiple tools" but **multiple tool sources** -- three fundamentally
different integration paths that become LangChain tools in different ways:
`langchain-mcp-adapters` converts MCP tools via `tools/list`,
`TavilySearchResults` is directly a LangChain tool, and `@tool` converts
a Python function. In the end, they all land as a flat list in
`llm.bind_tools(tools)` -- where they become identical for the LLM. The common
denominator is the LangChain tool interface -- itself an abstraction, fitting the theme of this phase.

**System prompt instructions are preferences, not guarantees.** "Search locally
first" can be overridden by any query -- intentionally or not. For critical
orderings, you need an explicit graph edge (`add_edge`), not a
prompt instruction. The more important the flow, the more it must be wired
in the graph, not in the system prompt.

**Tool descriptions are functional code.** The LLM decides which tool
to call based on the docstrings. A poorly described tool will be ignored
-- regardless of how good the rest of the agent is. Writing docstrings is
therefore not a documentation task but part of the implementation.

**Adapter libraries are unstable.** `langchain-mcp-adapters` changed its API between
versions -- `MultiServerMCPClient` can no longer be used as a context
manager. In a young ecosystem, breaking changes are the
rule, not the exception. Pinning dependencies and explicit
version notes in the documentation are mandatory.

**Extensibility is the payoff of the abstraction.** Adding a new tool
means: write a function in `tools.py`, add it to the `all_tools` list
in `main.py` -- done. The graph doesn't need to be touched. This is the
practical proof that the abstractions from Block 2.1 and 2.2 are composable.
