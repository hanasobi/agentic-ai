# Phase 2: Abstractions

> **Context:** Second phase in the learning path "Agentic AI -- From Concept to Production"
> **Target audience:** ML/MLOps engineers who want to put a manually built agent on a solid foundation
> **Prerequisite:** Phase 1 (hand-built ReAct agent, direct Anthropic API)

---

## Problem Statement

In Phase 1 we built a ReAct agent manually: a Python loop,
direct Anthropic API calls, state as a Python list in memory. It works --
but it doesn't scale:

- **No checkpointing:** On a crash, the agent restarts from scratch.
- **No conditional branching:** The loop is linear.
- **Tightly coupled tools:** Each tool is directly bound to this one agent.
- **No reusability:** Tools cannot be used by other clients.

Phase 2 answers: **Which abstractions are worth it -- and what do they enable
that wasn't possible before?**

---

## Guiding Principle: From Abstraction to Composition

Abstractions don't create new capabilities -- they make existing capabilities
**composable, testable, and interoperable**. The value of an abstraction is not
that it makes things more convenient, but that it **enables** things
that wouldn't be possible without it:

- Without explicit state, no checkpointing, no isolated testability, no debugging
  via traces.
- Without standardized tool integration, no reusability across client boundaries.

Blocks 1 and 2 each introduce one abstraction. Block 3 shows the payoff:
Because both abstractions are cleanly separated, they can be freely combined.

---

## Block 2.1 -- Framework Abstraction (LangGraph)

**Directory:** [block-1-langgraph-basics/](block-1-langgraph-basics/)

### The Problem

The manual ReAct loop from Phase 1 has no persisted state, no
conditional branching, and no crash recovery. More than that: the control flow
lives implicitly in the `for` loop -- not visible, not testable.

### The Abstraction

**StateGraph** models the agent as a directed graph with cycles.
Each node is a Python function; edges determine the control flow;
the state flows through the entire graph with type annotations as a `TypedDict`.

```
[START] --> [Node A] --> [Node B] --> [Node C]
                                     |
                                Condition?
                                No: back to [Node A]
                                Yes: [Node D] --> [END]
```

Cycles, conditional branching, and typed state -- things a `for` loop
cannot express. Checkpointing persists the state after each node --
crash recovery out of the box.

### Key Insights

**Explicit state is the core of LangGraph.** Without typed state, no
checkpointing, no isolated testability, no debugging via traces.

**Checkpointing out of the box.** The state is persisted after each node --
crash recovery without custom infrastructure.

**More abstraction, less direct control.** The graph structure requires
more onboarding than a simple loop. The tradeoff: less transparency
in the details, but scalability, testability, and the foundation for
multi-agent systems (Phase 3).

---

## Block 2.2 -- Protocol Abstraction (MCP)

**Directory:** [block-2-mcp-server/](block-2-mcp-server/)

### The Problem

Tools are implemented directly in Python and tightly coupled to one agent.
How do you standardize tool integration so that the same tools can be used
by different clients?

### The Abstraction

The **Model Context Protocol (MCP)** defines how LLM applications communicate
with external data sources and tools -- "USB-C for AI tools."

An MCP server can run locally (as a subprocess via stdio) or remotely
(via HTTP/SSE). In Block 2.2 we build a local server -- but the
protocol is the same.

```python
mcp = FastMCP("Filesystem Server")

@mcp.tool()
def list_directory(path: str = ".") -> str:
    """Lists the contents of a directory."""
    ...

mcp.run(transport="stdio")
```

### Key Insights

**The standard creates interoperability.** The server declares its tools once.
Any MCP-compatible client can use them without changes to the server. The same
idea as REST or OpenAPI.

**MCP is young -- production risks are real.** Breaking changes between
versions, missing tooling for monitoring and auth. Momentum is not
the same as stability.

---

## Block 2.3 -- Composition

**Directory:** [block-3-multi-tool-agent/](block-3-multi-tool-agent/)

### The Problem

How do you combine tools from different sources -- MCP servers, HTTP APIs,
native Python functions -- in a single agent?

### The Payoff

`langchain-mcp-adapters` converts MCP tools into LangChain-compatible tools.
The graph sees a flat list of tools -- regardless of where they come from:

```
MCP Server (stdio) --+
Tavily (HTTP)        +---> langchain-mcp-adapters ---> ToolNode ---> Agent
Python function    --+
```

This block proves that the abstractions from Block 1 (framework) and Block 2
(protocol) are composable: the agent combines three fundamentally different
tool sources without the graph knowing anything about it.

### Key Insights

**Three tool sources, one interface.** MCP server, HTTP API, and Python function
are converted to LangChain tools via different paths -- in the end they all
land in `llm.bind_tools(tools)`. The common denominator is the tool interface.

**Hard vs. soft control.** System prompt instructions are preferences,
not guarantees. For critical workflows, the order must be wired into the graph,
not into the prompt.

---

## The Three Blocks Together

```
Phase 1 (manual)               Phase 2 (Abstractions)
────────────────               ──────────────────────
Python loop            -->     StateGraph (LangGraph)           Block 2.1
Python list            -->     TypedDict + merge semantics      Block 2.1
No checkpointing       -->     SQLite checkpointing             Block 2.1
Direct tool impl.      -->     MCP standard (interoperable)     Block 2.2
Single tool source     -->     Any tool sources (adapters)      Block 2.3
```

Phase 2 does not add new agent capabilities. It introduces abstractions
that make what was manual and fragile in Phase 1 structured, testable, and
reusable -- and that can be freely combined.

---

## References & Further Reading

- **LangGraph Docs:** https://langchain-ai.github.io/langgraph/ -- State, checkpointing, graph API
- **MCP Spec:** https://spec.modelcontextprotocol.io -- Protocol definition, tools/resources/prompts
- **langchain-mcp-adapters:** https://github.com/langchain-ai/langchain-mcp-adapters -- MCP --> LangChain tools
