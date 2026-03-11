# Phase 5: Agentic MLOps

> **Context:** Fifth phase in the learning path "Agentic AI -- From Concept to Production"
> **Target audience:** ML/MLOps engineers who want to integrate agents into existing MLOps infrastructure
> **Prerequisite:** Phase 4 (Production Engineering)

---

## Problem Statement

In Phases 1--4 we learned how to design, implement, and operate agents in production. Now we apply what we've learned to a concrete MLOps example: an agent that accesses MLflow directly -- comparing experiments, checking model deployments, querying alias strategies -- without UI navigation or manual API calls.

We go two steps further: (a) deployment in a Kubernetes cluster so the team can use the agent, and (b) fully autonomous operation with a self-hosted LLM and tracing -- data-sovereign, without external dependencies.

---

## Guiding Principle: MCP as a Bridge Between Agent and Tool

Model Context Protocol (MCP) decouples the agent from the tool implementation. The agent doesn't know whether it's talking to MLflow, Jira, or Slack -- it calls standardized tools. The MCP server translates between agent and backend.

> An agent is only as useful as the tools it can access.
> MCP standardizes this access.

---

## Block 5.1 -- MCP Server

**Directory:** [block-1-mlflow-mcp-server/](block-1-mlflow-mcp-server/)

### The Problem

MLflow has a REST API, but an LLM agent can't use it directly. It needs typed tools with descriptions, parameters, and error handling.

### The Solution

A **FastMCP server** with 8 tools: 5 for tracking (experiments, runs, metrics) and 3 for the Model Registry (aliases, versions). stdio transport for local use, testable via the MCP Inspector.

### Key Insight

stdio transport is not a shared server. Each client starts its own subprocess. For cluster use (Block 5.3), the MCP server must run as its own deployment with SSE/HTTP transport.

---

## Block 5.2 -- ReAct Agent

**Directory:** [block-2-mlflow-agent/](block-2-mlflow-agent/)

### The Problem

The MCP tools exist, but there is no agent that uses them. The step from tool provider to interactive analysis system is missing.

### The Solution

A **LangGraph ReAct agent** with ToolNode and MemorySaver. The agent decides which MLflow tools it needs, calls them, interprets the results, and performs follow-up queries as needed. Multi-turn conversations via `thread_id`.

### Key Insight

`ToolNode` does more than expected: tool lookup, argument passing, error handling, state update. The agent node only decides *what* gets called -- ToolNode takes care of the *how*.

---

## Block 5.3 -- Kubernetes Deployment

**Directory:** [block-3-deployment/](block-3-deployment/)

### The Problem

The agent from Block 5.2 runs locally in the terminal. Other engineers on the team can't use it. Sessions are lost when the process ends.

### The Solution

**FastAPI REST service** in a Kubernetes cluster with persistent sessions (AsyncSqliteSaver on EBS). The MCP server runs as a stdio subprocess in the same pod.

### Key Insight

"Works locally" and "works in a container" are two different statements. Subprocesses don't automatically inherit env vars in Kubernetes -- `"env": {**os.environ}` is required. StorageClass must be set explicitly when no default exists.

---

## Block 5.4 -- Tracing with Langfuse

**Directory:** [block-4-tracing/](block-4-tracing/)

### The Problem

The agent runs in the cluster, but we can't see what's happening. How many tool calls per request? What latency? What costs?

### The Solution

**Langfuse** (self-hosted) as the tracing backend. Integration via the LangChain callback pattern -- two lines of code, no node and no prompt changed. Deployment via ArgoCD (GitOps).

### Key Insights

**Callback pattern:** Tracing is a cross-cutting concern. The `CallbackHandler` listens to lifecycle events (LLM call start/end, tool call start/end) and extracts data -- orthogonal to the business logic.

**Parallel tool calls visible:** Claude returns multiple `tool_use` blocks in a single response. In the trace: one `agent` span with 6 parallel `tool` spans -- instead of 6 sequential cycles.

---

## Block 5.5 -- Self-Hosted LLM

**Directory:** [block-5-self-hosted-llm/](block-5-self-hosted-llm/)

### The Problem

The agent uses the Anthropic API -- prompts go to an external service, every call costs pay-per-token, and an API key is required.

### The Solution

**vLLM** with Qwen 2.5 7B (AWQ-quantized) as its own pod in the cluster. `ChatAnthropic` becomes `ChatOpenAI` (vLLM is OpenAI-compatible). Everything stays cluster-internal -- no external traffic for LLM calls.

### Key Insight

The total runtime is shorter than with Claude (15.6s vs 17.4s) because all calls (LLM, MLflow, Langfuse) stay cluster-internal. Parallel tool calls also work with Qwen -- enabled by vLLM's `--enable-auto-tool-choice` flag.

---

## The Five Blocks Together

```
MCP Server  →  ReAct Agent  →  Deployment  →  Tracing  →  Self-Hosted LLM
     ↓              ↓              ↓             ↓              ↓
  Tool access    Analysis      Team access   Visibility     Data
  to MLflow      logic         in cluster    in Langfuse    sovereignty
```

Each block builds on the previous one. The end result is a fully cluster-internal MLOps agent: its own LLM, its own tracing, persistent sessions -- without external API dependencies.

## Lesson Learned

**MCP decouples the agent from the backend.** The agent knows no MLflow URLs, no API versions, no authentication. The MCP server abstracts all of that. If the MLflow API changes, only the server changes -- not the agent.

**From local to cluster in three steps.** Block 5.2 (local) -> Block 5.3 (Kubernetes) -> Block 5.4 (tracing) -- the agent code remains nearly unchanged throughout. Separation of concerns makes this possible: business logic (agent), infrastructure (deployment), observability (tracing) are orthogonal layers.

**Self-hosted LLM is an infrastructure decision, not a code decision.** Switching from Claude to Qwen/vLLM requires 5 lines of code changes. The real work lies in the GPU infrastructure: node labels, tolerations, VRAM budgeting, model download times.

---

## References & Further Reading

- **Model Context Protocol:** https://modelcontextprotocol.io -- Specification and SDKs
- **LangGraph Docs:** https://langchain-ai.github.io/langgraph/ -- StateGraph, ToolNode, Checkpointing
- **vLLM:** https://docs.vllm.ai -- OpenAI-compatible serving for open-source models
- **Langfuse:** https://langfuse.com -- Self-hosted LLM Observability
- **ArgoCD:** https://argo-cd.readthedocs.io -- GitOps for Kubernetes
