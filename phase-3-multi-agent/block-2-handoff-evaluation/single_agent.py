"""
single_agent.py -- Single agent with all tools (Pattern A)

A single agent with bind_tools + ToolNode.
No supervisor, no sub-agents -- the LLM decides everything.

For comparison with handoff and supervisor.

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

import logging
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from state import IncidentState

logger = logging.getLogger(__name__)

SIMULATION_DIR = Path(__file__).parent / "simulation"
RUNBOOK_MAP = {"oom": "runbooks/oom.md", "timeout": "runbooks/timeout.md"}


@tool
def analyze_logs(log_path: str) -> str:
    """Liest und analysiert eine Log-Datei. Gibt den Inhalt zurueck.

    Args:
        log_path: Pfad zur Log-Datei relativ zu simulation/ (z.B. 'logs/oom.log')
    """
    path = SIMULATION_DIR / log_path
    if not path.exists():
        return f"Log-Datei nicht gefunden: {log_path}"
    return path.read_text(encoding="utf-8")


@tool
def lookup_runbook(category: str) -> str:
    """Laedt das Runbook fuer eine Fehler-Kategorie.

    Args:
        category: Fehler-Kategorie ('oom' oder 'timeout')
    """
    runbook_file = RUNBOOK_MAP.get(category)
    if not runbook_file:
        return f"Kein Runbook fuer Kategorie '{category}' verfuegbar."
    path = SIMULATION_DIR / runbook_file
    return path.read_text(encoding="utf-8")


SYSTEM_PROMPT = """Du bist ein erfahrener SRE (Site Reliability Engineer).

Du hast Zugriff auf zwei Tools:
1. analyze_logs: Liest Log-Dateien und gibt den Inhalt zurueck
2. lookup_runbook: Laedt das passende Runbook fuer eine Fehler-Kategorie

Vorgehen:
1. Lese die Logs mit analyze_logs
2. Bestimme die Fehler-Kategorie (oom oder timeout)
3. Lade das Runbook mit lookup_runbook
4. Erstelle einen strukturierten Incident-Report mit:
   - Fehler-Kategorie und Schwere
   - Wichtigste Erkenntnisse aus den Logs
   - Sofortmassnahmen (NUR aus dem Runbook)
   - Naechste Schritte (NUR aus dem Runbook)

WICHTIG: Erfindet keine Informationen. Nutze nur was in Logs und Runbook steht."""


TOOLS = [analyze_logs, lookup_runbook]


def create_single_agent():
    """Creates the single agent as a LangGraph graph (Pattern A)."""
    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")
    llm_with_tools = llm.bind_tools(TOOLS)

    def agent_node(state: IncidentState) -> dict:
        messages = state.get("_messages", [])
        if not messages:
            messages = [HumanMessage(content=(
                f"Incident: {state['incident']}\n"
                f"Log-Datei: {state['log_path']}"
            ))]

        response = llm_with_tools.invoke(
            [SystemMessage(content=SYSTEM_PROMPT)] + messages
        )
        tool_calls = getattr(response, "tool_calls", [])
        logger.info("Single-Agent: %d Tool-Call(s)", len(tool_calls))

        return {
            "_messages": messages + [response],
            "llm_calls": state.get("llm_calls", 0) + 1,
            "step_count": state.get("step_count", 0) + 1,
        }

    def extract_report(state: IncidentState) -> dict:
        """Extracts the final report from the last message."""
        messages = state.get("_messages", [])
        last = messages[-1] if messages else None
        report = last.content if last and hasattr(last, "content") else "Kein Report erstellt."
        return {"report": report}

    # messages_key="_messages": ToolNode and tools_condition look for
    # "messages" by default -- we use "_messages".
    tool_node = ToolNode(TOOLS, handle_tool_errors=True, messages_key="_messages")

    builder = StateGraph(IncidentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)
    builder.add_node("extract", extract_report)

    builder.add_edge(START, "agent")
    # Point tools_condition to "_messages" as well.
    # END is redirected to "extract" so the report node always runs.
    builder.add_conditional_edges(
        "agent",
        lambda state: tools_condition(state, messages_key="_messages"),
        {"tools": "tools", END: "extract"},
    )
    builder.add_edge("tools", "agent")
    builder.add_edge("extract", END)

    return builder.compile()
