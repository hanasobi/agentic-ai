"""
graph.py -- StateGraph definition for the research agent

Defines the LangGraph graph with four nodes and a
conditional edge for quality evaluation.

Graph structure:
    [START] -> [plan] -> [research] -> [evaluate]
                  ^                        |
                  |                   Quality OK?
                  |                   No: loop back
                  +----------<-----------+
                                     Yes: continue
                                          |
                                     [summarize] -> [END]

Block: Phase 2, Block 2.1 -- LangGraph Basics & State Management
"""

import logging
import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from state import ResearchState
from nodes import (
    plan_node,
    research_node,
    evaluate_node,
    summarize_node,
    route_after_evaluation,
)

logger = logging.getLogger(__name__)


def create_research_graph(checkpointer=None):
    """Creates the research agent as a LangGraph StateGraph.

    Args:
        checkpointer: Optional SqliteSaver for checkpointing.
                      If None, no checkpointing is used.

    Returns:
        Compiled graph, ready for .invoke().
    """
    builder = StateGraph(ResearchState)

    # --- Add nodes ---
    builder.add_node("plan", plan_node)
    builder.add_node("research", research_node)
    builder.add_node("evaluate", evaluate_node)
    builder.add_node("summarize", summarize_node)

    # --- Define edges ---
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "research")
    builder.add_edge("research", "evaluate")

    # Conditional edge: evaluate -> plan (retry) OR summarize
    builder.add_conditional_edges(
        "evaluate",
        route_after_evaluation,
        {
            "plan": "plan",
            "summarize": "summarize",
        },
    )

    builder.add_edge("summarize", END)

    # --- Compile ---
    graph = builder.compile(checkpointer=checkpointer)
    logger.info("Research-Graph erstellt und kompiliert")

    return graph


def create_checkpointer(db_path: str = ":memory:") -> SqliteSaver:
    """Creates a SQLite checkpointer.

    Args:
        db_path: Path to the SQLite database.
                 ":memory:" for in-memory (tests),
                 "research_agent.db" for persistent storage.

    Returns:
        SqliteSaver instance.
    """
    conn = sqlite3.connect(db_path, check_same_thread=False)
    return SqliteSaver(conn)
