"""
handoff_graph.py -- Handoff pattern: Fixed pipeline

Each agent hands off directly to the next -- no supervisor.
This is Pattern C (fixed graph) in its purest form.

Comparison with supervisor (Block 3.1):
  Supervisor: log_analyst -> supervisor -> runbook_agent -> supervisor -> reporter
  Handoff:    log_analyst -> runbook_agent -> reporter

Advantages of handoff:
- Fewer LLM calls (no supervisor overhead)
- Deterministic
- Easier to debug

Disadvantages of handoff:
- No central control
- No global overview of state
- Flexibility must be coded into each agent

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

import logging
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from pydantic import BaseModel
from typing import Literal
from langgraph.graph import StateGraph, START, END

from state import IncidentState

logger = logging.getLogger(__name__)

SIMULATION_DIR = Path(__file__).parent / "simulation"
RUNBOOK_MAP = {"oom": "runbooks/oom.md", "timeout": "runbooks/timeout.md"}

LLM = ChatAnthropic(model="claude-haiku-4-5-20251001")


# =============================================================================
# Structured outputs (solution for hallucination problem from Block 3.1)
# =============================================================================

class LogAnalysis(BaseModel):
    category: Literal["oom", "timeout", "unknown"]
    severity: Literal["critical", "high", "medium", "low"]
    patterns: list[str]
    summary: str


class RunbookResult(BaseModel):
    sofortmassnahmen: list[str]
    befehle: list[str]
    naechste_schritte: list[str]


class IncidentReport(BaseModel):
    title: str
    summary: str
    root_cause: str
    sofortmassnahmen: list[str]
    naechste_schritte: list[str]


# =============================================================================
# Agent nodes (inline, no sub-graph needed)
# =============================================================================

def log_analyst_node(state: IncidentState) -> dict:
    """Reads logs and categorizes the error (using structured output)."""
    log_path = SIMULATION_DIR / state.get("log_path", "")

    if not log_path.exists():
        return {
            "feedback": f"Log-Datei nicht gefunden: {state.get('log_path')}",
            "step_count": state.get("step_count", 0) + 1,
        }

    log_content = log_path.read_text(encoding="utf-8")

    analysis: LogAnalysis = LLM.with_structured_output(LogAnalysis).invoke(
        [HumanMessage(content=f"Incident: {state['incident']}\n\nLogs:\n{log_content}")]
    )
    logger.info("Log-Analyse: Kategorie=%s, Schwere=%s", analysis.category, analysis.severity)

    return {
        "log_analysis": f"Kategorie: {analysis.category}\nSchwere: {analysis.severity}\nMuster: {', '.join(analysis.patterns)}\nZusammenfassung: {analysis.summary}",
        "error_category": analysis.category,
        "llm_calls": state.get("llm_calls", 0) + 1,
        "step_count": state.get("step_count", 0) + 1,
    }


def runbook_agent_node(state: IncidentState) -> dict:
    """Loads runbook and generates action recommendations (using structured output)."""
    if state.get("feedback"):
        return {"step_count": state.get("step_count", 0) + 1}

    runbook_file = RUNBOOK_MAP.get(state.get("error_category", "unknown"))
    if not runbook_file:
        return {
            "runbook": f"Kein Runbook fuer Kategorie '{state.get('error_category')}' verfuegbar.",
            "step_count": state.get("step_count", 0) + 1,
        }

    runbook_content = (SIMULATION_DIR / runbook_file).read_text(encoding="utf-8")

    result: RunbookResult = LLM.with_structured_output(RunbookResult).invoke(
        [HumanMessage(content=f"Log-Analyse:\n{state['log_analysis']}\n\nRunbook:\n{runbook_content}")]
    )
    logger.info("Runbook geladen: %s", runbook_file)

    runbook_text = (
        "Sofortmassnahmen:\n" + "\n".join(f"- {m}" for m in result.sofortmassnahmen) +
        "\n\nBefehle:\n" + "\n".join(f"  {b}" for b in result.befehle) +
        "\n\nNaechste Schritte:\n" + "\n".join(f"- {s}" for s in result.naechste_schritte)
    )

    return {
        "runbook": runbook_text,
        "llm_calls": state.get("llm_calls", 0) + 1,
        "step_count": state.get("step_count", 0) + 1,
    }


def reporter_node(state: IncidentState) -> dict:
    """Creates structured incident report (using structured output)."""
    if state.get("feedback"):
        return {
            "report": f"FEHLER: {state['feedback']}",
            "step_count": state.get("step_count", 0) + 1,
        }

    report: IncidentReport = LLM.with_structured_output(IncidentReport).invoke(
        [HumanMessage(content=(
            f"Incident: {state['incident']}\n\n"
            f"Log-Analyse:\n{state.get('log_analysis', '')}\n\n"
            f"Runbook-Empfehlungen:\n{state.get('runbook', '')}"
        ))]
    )
    logger.info("Incident-Report erstellt")

    report_text = (
        f"# {report.title}\n\n"
        f"## Zusammenfassung\n{report.summary}\n\n"
        f"## Ursache\n{report.root_cause}\n\n"
        f"## Sofortmassnahmen\n" + "\n".join(f"- {m}" for m in report.sofortmassnahmen) +
        f"\n\n## Naechste Schritte\n" + "\n".join(f"- {s}" for s in report.naechste_schritte)
    )

    return {
        "report": report_text,
        "llm_calls": state.get("llm_calls", 0) + 1,
        "step_count": state.get("step_count", 0) + 1,
    }


# =============================================================================
# Handoff graph: fixed pipeline
# =============================================================================

def create_handoff_graph():
    """Creates the handoff graph as a fixed pipeline.

    Key difference from supervisor (Block 3.1):
    No supervisor node, no LLM routing.
    Each agent proceeds directly to the next.
    """
    builder = StateGraph(IncidentState)

    builder.add_node("log_analyst", log_analyst_node)
    builder.add_node("runbook_agent", runbook_agent_node)
    builder.add_node("reporter", reporter_node)

    # Fixed pipeline -- no conditional routing
    builder.add_edge(START, "log_analyst")
    builder.add_edge("log_analyst", "runbook_agent")
    builder.add_edge("runbook_agent", "reporter")
    builder.add_edge("reporter", END)

    return builder.compile()
