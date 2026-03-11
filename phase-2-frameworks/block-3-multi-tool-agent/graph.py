"""
graph.py -- Multi-Tool-Agent Graph

ReAct loop with three tool sources:
  - MCP Filesystem tools (Block 2.2)
  - Tavily web search
  - create_report (custom tool)

Graph structure:
    [START] -> [agent] -> [tools] -> [agent] -> ... -> [END]
                  |                                       ^
                  | no more tool calls                    |
                  +---------------------------------------+

Fallback: ToolNode catches exceptions and returns them as error
messages to the agent (handle_tool_errors=True).
The agent can then decide: try another tool or report the error.

Block: Phase 2, Block 2.3 -- Multi-Tool-Agent
"""

import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from state import AgentState

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Du bist ein hilfreicher Research-Assistent mit Zugriff auf drei Tool-Quellen:

1. Filesystem-Tools (list_directory, read_file, search_files, get_file_info):
   Nutze diese, um lokale Dateien im Projekt zu durchsuchen.

2. tavily_search_results_json: Nutze diese fuer aktuelle Informationen aus dem Web.

3. create_report: Nutze dieses Tool am Ende, um deine Erkenntnisse
   strukturiert zusammenzufassen.

Strategie:
- Suche zuerst lokal (search_files, dann read_file fuer relevante Dateien)
- Wenn lokal nicht genuegend Informationen: Web-Suche (tavily_search_results_json)
- Fasse am Ende immer mit create_report zusammen"""


def create_agent(tools: list):
    """Create the multi-tool agent as a LangGraph StateGraph.

    Args:
        tools: List of all available tools (MCP + Tavily + custom).

    Returns:
        Compiled graph, ready for .ainvoke().
    """
    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")
    llm_with_tools = llm.bind_tools(tools)

    def agent_node(state: AgentState) -> dict:
        """LLM decides which tools to call."""
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)

        tool_calls = getattr(response, "tool_calls", [])
        if tool_calls:
            logger.info("Agent ruft %d Tool(s) auf: %s", len(tool_calls), [t["name"] for t in tool_calls])
        else:
            logger.info("Agent ist fertig (keine Tool-Calls mehr)")

        return {"messages": [response]}

    # handle_tool_errors=True is the fallback path:
    # If a tool throws an exception, ToolNode returns an error message
    # as a ToolMessage instead of crashing the graph.
    # The agent sees the error and can decide what to do next.
    tool_node = ToolNode(tools, handle_tool_errors=True)

    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)

    builder.add_edge(START, "agent")

    # tools_condition: "tools" if last message has tool_calls, otherwise END
    builder.add_conditional_edges("agent", tools_condition)

    builder.add_edge("tools", "agent")

    return builder.compile()
