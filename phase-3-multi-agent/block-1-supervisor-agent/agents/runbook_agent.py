"""
runbook_agent.py -- Runbook Agent Sub-Agent

Reads the matching runbook based on the error category
and returns concrete fix suggestions.

Block: Phase 3, Block 3.1 -- Supervisor Agent
"""

import logging
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from state import IncidentState

logger = logging.getLogger(__name__)

SIMULATION_DIR = Path(__file__).parent.parent / "simulation"

RUNBOOK_MAP = {
    "oom": "runbooks/oom.md",
    "timeout": "runbooks/timeout.md",
}

SYSTEM_PROMPT = """Du bist ein erfahrener DevOps-Engineer.
Du hast ein Runbook erhalten und sollst konkrete, priorisierte Handlungsempfehlungen
fuer den aktuellen Incident ableiten.

Fokussiere dich auf:
1. SOFORTMASSNAHMEN: Was muss jetzt sofort getan werden? (max 3 Schritte)
2. BEFEHL ZUM KOPIEREN: Den wichtigsten kubectl-Befehl fuer die Sofortmassnahme
3. NAECHSTE SCHRITTE: Was sind die mittelfristigen Massnahmen?"""


def runbook_agent_node(state: IncidentState) -> dict:
    """Finds the matching runbook and derives recommended actions."""
    category = state.get("error_category", "unknown")
    runbook_file = RUNBOOK_MAP.get(category)

    if not runbook_file:
        logger.warning("Kein Runbook fuer Kategorie: %s", category)
        return {
            "runbook": f"Kein Runbook fuer Kategorie '{category}' verfuegbar. "
                       f"Manuelle Analyse erforderlich.",
        }

    runbook_path = SIMULATION_DIR / runbook_file
    runbook_content = runbook_path.read_text(encoding="utf-8")
    logger.info("Runbook geladen: %s", runbook_file)

    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")
    prompt = f"""Fehler-Kategorie: {category}

Log-Analyse:
{state.get('log_analysis', '')}

Runbook-Inhalt:
{runbook_content}

Leite konkrete Handlungsempfehlungen fuer diesen spezifischen Incident ab."""

    response = llm.invoke([HumanMessage(content=prompt)], config={"system": SYSTEM_PROMPT})
    logger.info("Runbook-Empfehlungen erstellt")

    return {"runbook": response.content}


def create_runbook_agent() -> StateGraph:
    """Creates the Runbook Agent as a compiled sub-graph."""
    builder = StateGraph(IncidentState)
    builder.add_node("runbook_agent", runbook_agent_node)
    builder.add_edge(START, "runbook_agent")
    builder.add_edge("runbook_agent", END)
    return builder.compile()
