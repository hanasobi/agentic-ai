"""
supervisor.py -- Supervisor Agent

Orchestrates the incident response workflow.
Decides which sub-agent to call next and handles
the feedback loop from the Log Analyst.

Workflow (normal case):
    START -> supervisor -> log_analyst -> supervisor -> runbook_agent -> supervisor -> reporter -> END

Feedback loop:
    START -> supervisor -> log_analyst -> supervisor (feedback) -> END (with error message)

Block: Phase 3, Block 3.1 -- Supervisor Agent
"""

import logging
from pathlib import Path
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from pydantic import BaseModel
from langgraph.graph import StateGraph, START, END

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from state import IncidentState
from agents.log_analyst import create_log_analyst
from agents.runbook_agent import create_runbook_agent
from agents.reporter import create_reporter

logger = logging.getLogger(__name__)


# Structured output for the supervisor decision
class SupervisorDecision(BaseModel):
    next: Literal["log_analyst", "runbook_agent", "reporter", "FINISH"]
    reason: str


SYSTEM_PROMPT = """Du bist ein Incident-Response-Supervisor.
Du koordinierst ein Team aus spezialisierten Agenten:

- log_analyst: Analysiert Log-Dateien und kategorisiert Fehler.
  Aufrufen wenn: noch keine Log-Analyse vorhanden ist.
- runbook_agent: Sucht passendes Runbook und gibt Handlungsempfehlungen.
  Aufrufen wenn: Log-Analyse vorhanden, aber noch keine Runbook-Empfehlung.
- reporter: Erstellt den abschliessenden Incident-Report.
  Aufrufen wenn: Log-Analyse UND Runbook-Empfehlung vorhanden.
- FINISH: Workflow beenden.
  Aufrufen wenn: Report erstellt ist, oder ein unbehebbarer Fehler vorliegt.

Entscheide anhand des aktuellen Zustands welcher Agent als naechstes aufgerufen wird."""


def supervisor_node(state: IncidentState) -> dict:
    """Reads the current state and decides the next step."""

    # Feedback loop: Log Analyst requested more input
    if state.get("feedback"):
        logger.warning("Supervisor: Feedback vom Log-Analyst: %s", state["feedback"])
        return {"next": "FINISH"}

    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")
    llm_structured = llm.with_structured_output(SupervisorDecision)

    status = f"""Aktueller Incident-Status:
- Incident: {state['incident']}
- Log-Analyse: {'vorhanden' if state.get('log_analysis') else 'FEHLT'}
- Fehler-Kategorie: {state.get('error_category', 'unbekannt')}
- Runbook-Empfehlung: {'vorhanden' if state.get('runbook') else 'FEHLT'}
- Report: {'vorhanden' if state.get('report') else 'FEHLT'}

Welcher Agent soll als naechstes aufgerufen werden?"""

    decision = llm_structured.invoke(
        [HumanMessage(content=status)],
        config={"system": SYSTEM_PROMPT},
    )
    logger.info("Supervisor-Entscheidung: %s (%s)", decision.next, decision.reason)

    return {"next": decision.next}


def route(state: IncidentState) -> str:
    """Routing function for conditional edges."""
    return state["next"]


def create_supervisor_graph():
    """Creates the supervisor graph with all sub-agents.

    Key design concept: Sub-agents are embedded as nodes
    in the supervisor graph -- not as tools.
    Each sub-agent is an independently compiled graph.

    Returns:
        Compiled supervisor graph.
    """
    builder = StateGraph(IncidentState)

    # Supervisor node
    builder.add_node("supervisor", supervisor_node)

    # Sub-agents as nodes (compiled sub-graphs)
    builder.add_node("log_analyst", create_log_analyst())
    builder.add_node("runbook_agent", create_runbook_agent())
    builder.add_node("reporter", create_reporter())

    # Entry point: always starts at the supervisor
    builder.add_edge(START, "supervisor")

    # Supervisor decides where to route
    builder.add_conditional_edges(
        "supervisor",
        route,
        {
            "log_analyst": "log_analyst",
            "runbook_agent": "runbook_agent",
            "reporter": "reporter",
            "FINISH": END,
        },
    )

    # All sub-agents return to the supervisor
    builder.add_edge("log_analyst", "supervisor")
    builder.add_edge("runbook_agent", "supervisor")
    builder.add_edge("reporter", "supervisor")

    return builder.compile()
