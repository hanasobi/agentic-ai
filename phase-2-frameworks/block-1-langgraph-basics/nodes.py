"""
nodes.py -- Node functions for the research agent

Implements the four nodes of the LangGraph graph:
- plan_node: Generates search queries from the research question
- research_node: Performs DuckDuckGo search
- evaluate_node: Evaluates source quality via LLM
- summarize_node: Creates structured summary via LLM

As well as the routing function:
- route_after_evaluation: Decides whether to re-research

Block: Phase 2, Block 2.1 -- LangGraph Basics & State Management
"""

import logging
import os

from duckduckgo_search import DDGS
from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from state import ResearchState

logger = logging.getLogger(__name__)


# =============================================================================
# Pydantic models for structured output
# =============================================================================


class SearchPlan(BaseModel):
    """Structured search plan from the plan node."""

    search_queries: list[str] = Field(
        description="Liste von 2-3 konkreten Suchbegriffen fuer eine Web-Suche"
    )


class QualityEvaluation(BaseModel):
    """Structured quality evaluation from the evaluate node."""

    score: float = Field(
        description="Qualitaetsscore von 0.0 bis 1.0",
        ge=0.0,
        le=1.0,
    )
    feedback: str = Field(
        description="Konkretes Feedback: Was fehlt oder koennte verbessert werden?"
    )


# =============================================================================
# LLM configuration
# =============================================================================


def _get_llm(model: str = "claude-haiku-4-5-20251001") -> ChatAnthropic:
    """Creates a ChatAnthropic instance."""
    return ChatAnthropic(
        model=model,
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
        max_tokens=1024,
    )


# =============================================================================
# Node functions
# =============================================================================


def plan_node(state: ResearchState) -> dict:
    """Planning node: Generates search queries from the research question.

    Reads: query, quality_feedback, iteration
    Writes: search_queries
    """
    logger.info("Plan-Knoten: Generiere Suchbegriffe")

    prompt = (
        f"Forschungsfrage: {state['query']}\n\n"
        "Generiere 2-3 konkrete Suchbegriffe fuer eine Web-Suche. "
        "Die Suchbegriffe sollen unterschiedliche Aspekte der Frage abdecken."
    )

    # On retry: incorporate feedback
    if state["iteration"] > 0 and state["quality_feedback"]:
        prompt += (
            f"\n\nFeedback aus vorheriger Bewertung:\n"
            f"{state['quality_feedback']}\n\n"
            "Passe die Suchbegriffe an, um die genannten Luecken zu schliessen."
        )

    try:
        llm = _get_llm()
        structured_llm = llm.with_structured_output(SearchPlan)
        result = structured_llm.invoke(prompt)
        search_queries = result.search_queries
        logger.info(f"Plan-Knoten: {len(search_queries)} Suchbegriffe generiert")
    except Exception as e:
        logger.warning(f"Plan-Knoten: LLM-Fehler ({e}), verwende Fallback")
        search_queries = [state["query"]]

    return {"search_queries": search_queries}


def research_node(state: ResearchState) -> dict:
    """Research node: Performs DuckDuckGo search.

    Reads: search_queries, iteration
    Writes: sources (accumulated via operator.add), iteration
    """
    logger.info(
        f"Research-Knoten: Iteration {state['iteration'] + 1}, "
        f"{len(state['search_queries'])} Suchbegriffe"
    )

    new_sources: list[str] = []

    for query in state["search_queries"]:
        try:
            ddgs = DDGS()
            results = ddgs.text(query, max_results=3)
            for r in results:
                formatted = f"**{r['title']}** ({r['href']})\n{r['body']}"
                new_sources.append(formatted)
            logger.info(f"Research-Knoten: '{query}' -> {len(results)} Ergebnisse")
        except Exception as e:
            logger.warning(f"Research-Knoten: Suche fehlgeschlagen fuer '{query}': {e}")

    logger.info(f"Research-Knoten: {len(new_sources)} neue Quellen gefunden")

    return {
        "sources": new_sources,
        "iteration": state["iteration"] + 1,
    }


def evaluate_node(state: ResearchState) -> dict:
    """Evaluation node: Evaluates source quality via LLM.

    Reads: query, sources
    Writes: quality_score, quality_feedback
    """
    logger.info(f"Evaluate-Knoten: Bewerte {len(state['sources'])} Quellen")

    sources_text = "\n---\n".join(state["sources"]) if state["sources"] else "(keine Quellen)"

    prompt = (
        f"Forschungsfrage: {state['query']}\n\n"
        f"Gesammelte Quellen ({len(state['sources'])} Stueck):\n"
        f"{sources_text}\n\n"
        "Bewerte auf einer Skala von 0.0 bis 1.0:\n"
        "- Relevanz: Beantworten die Quellen die Frage?\n"
        "- Abdeckung: Sind verschiedene Aspekte abgedeckt?\n"
        "- Qualitaet: Sind die Quellen vertrauenswuerdig?\n\n"
        "Wenn der Score unter 0.7 liegt, gib konkretes Feedback, "
        "welche Aspekte fehlen oder verbessert werden koennten."
    )

    try:
        llm = _get_llm()
        structured_llm = llm.with_structured_output(QualityEvaluation)
        evaluation = structured_llm.invoke(prompt)
        logger.info(f"Evaluate-Knoten: Score = {evaluation.score:.2f}")
        return {
            "quality_score": evaluation.score,
            "quality_feedback": evaluation.feedback,
        }
    except Exception as e:
        logger.warning(f"Evaluate-Knoten: LLM-Fehler ({e}), setze Score auf 0.0")
        return {
            "quality_score": 0.0,
            "quality_feedback": f"Bewertung fehlgeschlagen: {e}",
        }


def summarize_node(state: ResearchState) -> dict:
    """Summary node: Creates a structured summary.

    Reads: query, sources
    Writes: summary
    """
    logger.info(f"Summarize-Knoten: Fasse {len(state['sources'])} Quellen zusammen")

    sources_text = "\n---\n".join(state["sources"]) if state["sources"] else "(keine Quellen)"

    prompt = (
        f"Forschungsfrage: {state['query']}\n\n"
        f"Quellen:\n{sources_text}\n\n"
        "Erstelle eine umfassende, gut strukturierte Zusammenfassung:\n"
        "- Beantworte die Forschungsfrage direkt\n"
        "- Nutze Informationen aus den Quellen\n"
        "- Strukturiere die Antwort mit Zwischenueberschriften\n"
        "- Gib die wichtigsten Quellen als Referenzen an"
    )

    try:
        llm = _get_llm()
        response = llm.invoke(prompt)
        summary = response.content
        logger.info(f"Summarize-Knoten: Zusammenfassung erstellt ({len(summary)} Zeichen)")
    except Exception as e:
        logger.warning(f"Summarize-Knoten: LLM-Fehler ({e})")
        summary = f"Zusammenfassung konnte nicht erstellt werden: {e}"

    return {"summary": summary}


# =============================================================================
# Routing function
# =============================================================================


def route_after_evaluation(state: ResearchState) -> str:
    """Decides on the next step after evaluation.

    Conditions for 'summarize':
    - quality_score >= 0.7 (sufficient quality)
    - OR iteration >= max_iterations (guardrail reached)

    Otherwise: back to 'plan' (re-plan with feedback).
    """
    if state["quality_score"] >= 0.7:
        logger.info(
            f"Routing: Qualitaet ausreichend ({state['quality_score']:.2f}) "
            "-> Zusammenfassung"
        )
        return "summarize"

    if state["iteration"] >= state["max_iterations"]:
        logger.warning(
            f"Routing: Max Iterationen ({state['max_iterations']}) erreicht "
            f"bei Qualitaet {state['quality_score']:.2f} -> Zusammenfassung erzwungen"
        )
        return "summarize"

    logger.info(
        f"Routing: Qualitaet ungenuegend ({state['quality_score']:.2f}), "
        f"Iteration {state['iteration']}/{state['max_iterations']} "
        "-> Erneute Planung"
    )
    return "plan"
