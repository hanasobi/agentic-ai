"""
log_analyst.py -- Log Analyst Sub-Agent

Reads the log file and categorizes the error.
Returns a structured result or signals to the supervisor
via feedback that more input is needed.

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

SYSTEM_PROMPT = """Du bist ein erfahrener Site Reliability Engineer (SRE).
Deine Aufgabe: Analysiere die bereitgestellten Logs und kategorisiere den Fehler.

Ausgabe-Format:
1. KATEGORIE: Eine von: "oom" (Out of Memory), "timeout" (Connection Timeout), "unknown"
2. SCHWERE: "critical" | "high" | "medium" | "low"
3. MUSTER: Die wichtigsten Fehlermuster die du erkannt hast (max 3 Stichpunkte)
4. ZUSAMMENFASSUNG: 2-3 Saetze was passiert ist

Wenn die Log-Datei nicht existiert oder leer ist, antworte mit:
FEEDBACK: Bitte stelle eine gueltigen Log-Pfad bereit."""


def log_analyst_node(state: IncidentState) -> dict:
    """Reads logs and categorizes the error.

    Feedback loop: If the log path does not exist,
    the agent signals to the supervisor that more input is needed.
    """
    log_path = SIMULATION_DIR / state.get("log_path", "")

    # Feedback loop: log file not found
    if not log_path.exists():
        logger.warning("Log-Datei nicht gefunden: %s", log_path)
        return {
            "feedback": f"Log-Datei nicht gefunden: {state.get('log_path')}. "
                        f"Bitte gueltigen Pfad angeben.",
            "next": "supervisor",
        }

    log_content = log_path.read_text(encoding="utf-8")
    logger.info("Log-Datei gelesen: %d Zeilen", len(log_content.splitlines()))

    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")
    prompt = f"""Incident-Beschreibung: {state['incident']}

Log-Inhalt:
{log_content}

Analysiere diese Logs gemaess deiner Anweisungen."""

    response = llm.invoke([HumanMessage(content=prompt)], config={"system": SYSTEM_PROMPT})
    analysis = response.content

    # Extract category from the response
    category = "unknown"
    if "oom" in analysis.lower() or "out of memory" in analysis.lower():
        category = "oom"
    elif "timeout" in analysis.lower() or "connection" in analysis.lower():
        category = "timeout"

    logger.info("Log-Analyse abgeschlossen. Kategorie: %s", category)

    return {
        "log_analysis": analysis,
        "error_category": category,
        "feedback": "",
        "next": "supervisor",
    }


def create_log_analyst() -> StateGraph:
    """Creates the Log Analyst as a compiled sub-graph."""
    builder = StateGraph(IncidentState)
    builder.add_node("log_analyst", log_analyst_node)
    builder.add_edge(START, "log_analyst")
    builder.add_edge("log_analyst", END)
    return builder.compile()
