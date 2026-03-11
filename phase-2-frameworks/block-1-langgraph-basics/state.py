"""
state.py -- State-Schema fuer den Research-Agenten

Definiert den geteilten Zustand (State), der durch alle Knoten
des LangGraph-Graphen fliesst. Jeder Knoten liest Teile des
States und gibt die veraenderten Felder zurueck.

Block: Phase 2, Block 2.1 -- LangGraph Grundlagen & State Management
"""

import operator
from typing import Annotated, TypedDict


class ResearchState(TypedDict):
    """Zustand des Research-Agenten.

    Felder:
        query: Die urspruengliche Forschungsfrage des Nutzers.
        search_queries: Vom Planungs-Knoten generierte Suchbegriffe.
        sources: Gesammelte Recherche-Ergebnisse (akkumuliert ueber Iterationen).
        summary: Die finale Zusammenfassung der Ergebnisse.
        quality_score: Bewertung der Qualitaet (0.0 bis 1.0).
        quality_feedback: Feedback des Evaluators bei ungenuegender Qualitaet.
        iteration: Aktuelle Recherche-Iteration (startet bei 0).
        max_iterations: Maximale Anzahl erlaubter Recherche-Iterationen (Guardrail).
    """

    query: str
    search_queries: list[str]
    sources: Annotated[list[str], operator.add]
    summary: str
    quality_score: float
    quality_feedback: str
    iteration: int
    max_iterations: int
