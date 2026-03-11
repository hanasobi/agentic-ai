# Block 5.2: MLflow Analysis Agent

## What Is This?

A LangGraph ReAct agent that accesses the MLflow instance via MCP. The agent uses the MCP server from Block 5.1 as the tool provider and runs an interactive terminal loop for multi-turn conversations.

## Architecture

```
[START] → [agent] → [tools] → [agent] → ... → [END]
              |                                    ^
              | no more tool calls                 |
              +------------------------------------+
```

- **agent node:** LLM (still external here: Claude Sonnet) decides which tools to call
- **tools node:** `ToolNode` executes MCP tool calls and writes results back as `ToolMessage`
- **Routing:** `tools_condition` checks whether `tool_calls` are present in the LLM response
- **Checkpointer:** `MemorySaver` holds conversation history per `thread_id` in memory

## Files

```
block-2-mlflow-agent/
  graph.py           # LangGraph StateGraph with ReAct loop
  main.py            # Terminal loop with MCP client
  state.py           # AgentState (TypedDict with add_messages reducer)
  requirements.txt
```

## Setup

```bash
# Port-forward to the MLflow instance
kubectl port-forward svc/mlflow 5000:80 -n <namespace>
export MLFLOW_TRACKING_URI=http://localhost:5000
export ANTHROPIC_API_KEY=...

# Install dependencies
pip install -r requirements.txt
```

## Execution

```bash
python main.py
```

The agent starts an interactive loop. Example questions:

```
Question: What experiments are there?
Question: Show me the runs from the first experiment.
Question: Which models have Live status?
```

![First question: What experiments are there?](images/execution-question-1.png)

![Follow-up question: Show me the runs from the first experiment](images/execution-question-2.png)

Same `thread_id` = conversation continues (multi-turn). `exit` or `quit` terminates the agent.

## Lesson Learned

**ToolNode does more than expected.** It handles tool lookup (name -> Python function), argument passing (JSON -> kwargs), error handling (exception -> ToolMessage), and state update. The agent node only decides *what* gets called, ToolNode takes care of the *how*.

**"tools" is a magic string.** `tools_condition` returns the hardcoded string `"tools"`. The node name must be exactly that -- no compile error, no type check. A typo (`"tool"` instead of `"tools"`) leads to a runtime error. Workaround: explicit mapping as the third argument to `add_conditional_edges`.

**MemorySaver is intentionally in-memory.** No default for persistence -- when the process ends, the history is gone. For Block 5.3 (cluster), `AsyncSqliteSaver` is needed so that sessions survive restarts.
