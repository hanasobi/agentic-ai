"""
main.py -- Einstiegspunkt fuer den Research-Agenten

Fuehrt den LangGraph-basierten Research-Agenten mit einer
Beispiel-Forschungsfrage aus und zeigt den Ablauf im Terminal.

Voraussetzungen:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY="sk-..."

Ausfuehrung:
    python main.py

Block: Phase 2, Block 2.1 -- LangGraph Grundlagen & State Management
"""

import logging
import uuid

from graph import create_research_graph, create_checkpointer
from state import ResearchState

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger(__name__)


def run_research(query: str, max_iterations: int = 3) -> dict:
    """Fuehrt eine Recherche-Anfrage aus.

    Args:
        query: Die Forschungsfrage.
        max_iterations: Maximale Recherche-Iterationen (Guardrail).

    Returns:
        Der finale State als Dictionary.
    """
    checkpointer = create_checkpointer("research_agent.db")
    graph = create_research_graph(checkpointer=checkpointer)

    initial_state: ResearchState = {
        "query": query,
        "search_queries": [],
        "sources": [],
        "summary": "",
        "quality_score": 0.0,
        "quality_feedback": "",
        "iteration": 0,
        "max_iterations": max_iterations,
    }

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    logger.info(f"Starte Recherche: '{query}'")
    logger.info(f"Max Iterationen: {max_iterations}")

    result = graph.invoke(initial_state, config=config)

    return result


def main():
    print("=" * 60)
    print("Research-Agent -- Block 2.1: LangGraph Grundlagen")
    print("=" * 60)

    query = "Was sind die wichtigsten Entwicklungen im Bereich Agentic AI im Jahr 2025?"

    result = run_research(query)

    print()
    print("=" * 60)
    print("ERGEBNIS")
    print("=" * 60)
    print(f"Forschungsfrage: {result['query']}")
    print(f"Iterationen:     {result['iteration']}")
    print(f"Quellen:         {len(result['sources'])} Stueck")
    print(f"Qualitaetsscore: {result['quality_score']:.2f}")
    print()
    print("ZUSAMMENFASSUNG:")
    print("-" * 60)
    print(result["summary"])
    print("-" * 60)


if __name__ == "__main__":
    main()
