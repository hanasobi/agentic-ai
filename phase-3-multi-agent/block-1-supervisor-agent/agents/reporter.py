"""
reporter.py -- Reporter Sub-Agent

Creates a structured incident report from all
collected information.

Block: Phase 3, Block 3.1 -- Supervisor Agent
"""

import logging
from pathlib import Path
from datetime import datetime

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from state import IncidentState

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Du bist ein technischer Writer mit SRE-Erfahrung.
Erstelle einen praezisen Incident-Report im folgenden Format:

# Incident Report

## Zusammenfassung
[1-2 Saetze: Was ist passiert?]

## Fehler-Kategorie
[Kategorie und Schwere]

## Log-Analyse
[Wichtigste Erkenntnisse aus der Log-Analyse]

## Sofortmassnahmen
[Konkrete Schritte mit kubectl-Befehlen]

## Naechste Schritte
[Mittelfristige Massnahmen zur Vermeidung]

## Zeitstempel
[Zeitpunkt des Reports]"""


def reporter_node(state: IncidentState) -> dict:
    """Creates the final incident report."""
    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")

    prompt = f"""Incident-Beschreibung: {state['incident']}

Log-Analyse:
{state.get('log_analysis', 'Nicht verfuegbar')}

Runbook-Empfehlungen:
{state.get('runbook', 'Nicht verfuegbar')}

Zeitstempel: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Erstelle den Incident-Report."""

    response = llm.invoke([HumanMessage(content=prompt)], config={"system": SYSTEM_PROMPT})
    logger.info("Incident-Report erstellt")

    return {"report": response.content}


def create_reporter() -> StateGraph:
    """Creates the Reporter as a compiled sub-graph."""
    builder = StateGraph(IncidentState)
    builder.add_node("reporter", reporter_node)
    builder.add_edge(START, "reporter")
    builder.add_edge("reporter", END)
    return builder.compile()
