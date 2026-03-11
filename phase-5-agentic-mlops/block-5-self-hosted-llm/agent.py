"""
agent.py -- MLflow analysis agent with vLLM as LLM backend

Extension of Block 5.4: ChatAnthropic is replaced by ChatOpenAI (vLLM)
-- all other components are identical.

Change compared to Block 5.4:
    - from langchain_openai import ChatOpenAI
    - llm = ChatOpenAI(base_url=VLLM_BASE_URL, ...)

The graph, tools, FastAPI, and Langfuse remain unchanged.
This is the result of the abstraction via BaseChatModel.

Block: Phase 5, Block 5.5 -- Self-Hosted LLM (vLLM)
"""

import logging
import os
import sys
from typing import Annotated

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langfuse.langchain import CallbackHandler
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from typing_extensions import TypedDict

logger = logging.getLogger(__name__)

MCP_SERVER_PATH = os.getenv("MCP_SERVER_PATH", "/app/mlflow_server.py")
DB_PATH = os.getenv("DB_PATH", "/data/sessions.db")
VLLM_BASE_URL = os.getenv("VLLM_BASE_URL", "http://vllm-qwen25-7b.ml-models.svc.cluster.local:8000/v1")
VLLM_MODEL = os.getenv("VLLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")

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


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


async def create_graph(checkpointer):
    """Identical to Block 5.4 -- only llm differs."""
    client = MultiServerMCPClient(
        {
            "mlflow": {
                "command": sys.executable,
                "args": [MCP_SERVER_PATH],
                "transport": "stdio",
                "env": {**os.environ},
            }
        }
    )
    tools = await client.get_tools()
    logger.info("MCP Tools geladen (%d): %s", len(tools), [t.name for t in tools])

    # Only change: ChatAnthropic -> ChatOpenAI (vLLM-compatible)
    llm = ChatOpenAI(
        base_url=VLLM_BASE_URL,
        api_key="not-needed",   # vLLM without auth on internal network
        model=VLLM_MODEL,
    )
    llm_with_tools = llm.bind_tools(tools)

    def agent_node(state: AgentState) -> dict:
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)
        if getattr(response, "tool_calls", []):
            logger.info("Tool-Calls: %s", [t["name"] for t in response.tool_calls])
        else:
            logger.info("Agent fertig (keine weiteren Tool-Calls)")
        return {"messages": [response]}

    tool_node = ToolNode(tools, handle_tool_errors=True)

    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")

    graph = builder.compile(checkpointer=checkpointer)
    return graph


async def run_agent(graph, query: str, session_id: str) -> str:
    """Identical to Block 5.4 -- Langfuse tracing remains active."""
    handler = CallbackHandler()
    config = {
        "configurable": {"thread_id": session_id},
        "callbacks": [handler],
        "metadata": {"langfuse_session_id": session_id},
        "recursion_limit": 10,
    }
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content=query)]},
        config=config,
    )
    return result["messages"][-1].content
