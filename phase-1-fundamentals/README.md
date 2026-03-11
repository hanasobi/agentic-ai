# Phase 1: Fundamentals

> **Context:** First phase in the learning path "Agentic AI -- From Concept to Production"
> **Target audience:** ML/MLOps engineers who want to understand AI agents from the ground up
> **Prerequisites:** Basic knowledge of LLM APIs (Anthropic/OpenAI), Python

---

## Problem Statement

What distinguishes an AI agent from an LLM pipeline? Not the technology,
but the **architecture**: An agent has a loop, makes its own decisions,
and interacts with the outside world through tools. This phase builds
understanding from the ground up -- from theory to a working agent.

---

## Blocks

### Block 1.1 -- What Is an Agent?

**Directory:** [block-1-agent-anatomy/](block-1-agent-anatomy/)

Theoretical foundations: The four core components (LLM, ReAct loop, tool use, state),
system prompt as essential configuration, and optional architecture patterns
(explicit planning, reflection). With skeleton implementations in Python.

### Block 1.2 -- Tool Use

**Directory:** [block-2-tool-use/](block-2-tool-use/)

Isolated experiment: How does an LLM communicate with tools? The complete
tool use flow in six steps -- tool definition, LLM call, response parsing,
tool execution, sending back results, final answer.

### Block 1.3 -- Building an Agent

**Directory:** [block-3-react-agent/](block-3-react-agent/)

Concrete implementation: A ReAct agent from scratch, without a framework, directly
against the Anthropic API. Calculator and Wikipedia as tools. Solving multi-step
tasks with the ReAct loop.

---

## Learning Arc

```
Block 1.1: Understand    → What are the building blocks of an agent?
Block 1.2: Isolate       → How does a core component (tool use) work?
Block 1.3: Assemble      → Connect all components into a working agent
```

---

## Next Step

> [Phase 2: Frameworks & Protocols](../phase-2-frameworks/) -- The manual agent
  is migrated to LangGraph: TypedDict state, conditional edges, checkpointing,
  and MCP as tool protocol.
