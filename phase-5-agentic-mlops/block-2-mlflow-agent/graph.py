"""
graph.py -- MLflow analysis agent as a LangGraph ReAct loop

Graph structure:
    [START] -> [agent] -> [tools] -> [agent] -> ... -> [END]
                  |                                       ^
                  | no more tool calls                    |
                  +---------------------------------------+

The MemorySaver checkpointer keeps conversation history in memory.
Same thread_id = same session (multi-turn).

Block: Phase 5, Block 5.2 -- MLflow Analysis Agent
"""

import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from state import AgentState

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Du bist ein MLflow-Analyse-Agent mit Zugriff auf eine MLflow-Instanz.

Deine Tools decken zwei API-Gruppen ab:

Tracking API (Experimente & Runs):
- list_experiments: Alle Experimente auflisten (optional mit Namensfilter)
- get_runs: Runs eines Experiments mit Metriken und Parametern
- get_run_details: Vollstaendige Details eines einzelnen Runs
- compare_runs: Tabellarischer Metrik-Vergleich mehrerer Runs
- search_best_run: Besten Run nach einer Metrik finden

Model Registry API (Aliases & Deployments):
- list_registered_models: Alle registrierten Modelle
- get_model_aliases: Aliases eines Modells (Live, Candidate, Staged, Previous) mit Deployment-Datum
- get_model_version_by_alias: Details einer Version per Alias (z.B. "Live")

Strategie:
- Nutze mehrere Tools wenn noetig, um eine vollstaendige Antwort zu geben.
- Bei Fragen zu Deployments: erst get_model_aliases, dann get_model_version_by_alias fuer Details.
- Bei Fragen ueber mehrere Experimente: rufe get_runs fuer jedes Experiment auf.
- Antworte praezise mit den tatsaechlichen Werten aus den Tool-Ergebnissen."""


def create_agent(tools: list):
    """Creates the MLflow agent as a LangGraph StateGraph with MemorySaver.

    Args:
        tools: List of MLflow MCP tools.

    Returns:
        Compiled graph with in-memory checkpointer for multi-turn.
    """
    llm = ChatAnthropic(model="claude-sonnet-4-6")
    llm_with_tools = llm.bind_tools(tools)

    def agent_node(state: AgentState) -> dict:
        """LLM decides which tools to call."""
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)

        tool_calls = getattr(response, "tool_calls", [])
        if tool_calls:
            logger.info("Tool-Calls: %s", [t["name"] for t in tool_calls])
        else:
            logger.info("Agent fertig (keine weiteren Tool-Calls)")

        return {"messages": [response]}

    # handle_tool_errors=True: Tool exceptions are returned as ToolMessage
    # instead of crashing the graph. The agent sees the error and can react.
    tool_node = ToolNode(tools, handle_tool_errors=True)

    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")

    # MemorySaver keeps state per thread_id in memory.
    # Same thread_id = conversation continues (multi-turn).
    return builder.compile(checkpointer=MemorySaver())
