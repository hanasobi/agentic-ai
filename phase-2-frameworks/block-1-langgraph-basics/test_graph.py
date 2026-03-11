"""
Tests for Block 2.1: Research Agent Graph Topology

Tests:
- Graph compilation (with/without checkpointer)
- Run without loop (high quality on first attempt)
- Run with loop (low quality, then high)
- Guardrail: Max iterations forces summarization
- Checkpointing: State is persisted

All LLM and DuckDuckGo calls are mocked.

Block: Phase 2, Block 2.1 -- LangGraph Basics & State Management
"""

import sqlite3

import pytest
from unittest.mock import MagicMock, patch

from state import ResearchState


# =============================================================================
# Helper
# =============================================================================


def _make_initial_state(**overrides) -> ResearchState:
    """Creates an initial state for graph invocations."""
    defaults: ResearchState = {
        "query": "Test-Forschungsfrage",
        "search_queries": [],
        "sources": [],
        "summary": "",
        "quality_score": 0.0,
        "quality_feedback": "",
        "iteration": 0,
        "max_iterations": 3,
    }
    defaults.update(overrides)
    return defaults


# =============================================================================
# Tests: Graph compilation
# =============================================================================


class TestGraphCompilation:
    """Tests for graph creation and compilation."""

    def test_compiles_without_checkpointer(self):
        """Graph compiles without a checkpointer."""
        from graph import create_research_graph

        graph = create_research_graph()
        assert graph is not None

    def test_compiles_with_sqlite_checkpointer(self):
        """Graph compiles with in-memory SQLite checkpointer."""
        from graph import create_research_graph, create_checkpointer

        checkpointer = create_checkpointer(":memory:")
        graph = create_research_graph(checkpointer=checkpointer)
        assert graph is not None

    def test_graph_has_expected_nodes(self):
        """Graph contains all four nodes."""
        from graph import create_research_graph

        graph = create_research_graph()
        # LangGraph compiled graphs have get_graph()
        graph_def = graph.get_graph()
        node_ids = {node.id for node in graph_def.nodes.values()}

        assert "plan" in node_ids
        assert "research" in node_ids
        assert "evaluate" in node_ids
        assert "summarize" in node_ids


# =============================================================================
# Tests: Graph runs (with mocked nodes)
# =============================================================================


class TestGraphExecution:
    """Tests for graph execution with mocked dependencies."""

    @patch("nodes.DDGS")
    @patch("nodes._get_llm")
    def test_direct_path_high_quality(self, mock_get_llm, mock_ddgs_class):
        """High quality on first attempt -> no loop.

        Expected path: plan -> research -> evaluate -> summarize
        """
        from graph import create_research_graph
        from nodes import SearchPlan, QualityEvaluation

        # Mock LLM: different responses depending on the call
        mock_llm = MagicMock()
        call_count = {"n": 0}

        def structured_side_effect(model_class):
            mock_structured = MagicMock()

            if model_class == SearchPlan:
                mock_structured.invoke.return_value = SearchPlan(
                    search_queries=["test query"]
                )
            elif model_class == QualityEvaluation:
                mock_structured.invoke.return_value = QualityEvaluation(
                    score=0.9, feedback="Sehr gut."
                )
            return mock_structured

        mock_llm.with_structured_output.side_effect = structured_side_effect

        # Mock summarize (invoke directly)
        mock_summary_response = MagicMock()
        mock_summary_response.content = "Test-Zusammenfassung"
        mock_llm.invoke.return_value = mock_summary_response

        mock_get_llm.return_value = mock_llm

        # Mock DuckDuckGo
        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "Ergebnis", "href": "https://example.com", "body": "Inhalt"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        # Execute graph
        graph = create_research_graph()
        result = graph.invoke(_make_initial_state())

        assert result["summary"] == "Test-Zusammenfassung"
        assert result["quality_score"] == 0.9
        assert result["iteration"] == 1

    @patch("nodes.DDGS")
    @patch("nodes._get_llm")
    def test_loop_with_retry(self, mock_get_llm, mock_ddgs_class):
        """Low quality, then high -> one loop.

        Expected path: plan -> research -> evaluate -> plan -> research -> evaluate -> summarize
        """
        from graph import create_research_graph
        from nodes import SearchPlan, QualityEvaluation

        mock_llm = MagicMock()
        eval_call_count = {"n": 0}

        def structured_side_effect(model_class):
            mock_structured = MagicMock()

            if model_class == SearchPlan:
                mock_structured.invoke.return_value = SearchPlan(
                    search_queries=["query"]
                )
            elif model_class == QualityEvaluation:
                # First call: low, second: high
                if eval_call_count["n"] == 0:
                    mock_structured.invoke.return_value = QualityEvaluation(
                        score=0.3, feedback="Zu wenig Details."
                    )
                else:
                    mock_structured.invoke.return_value = QualityEvaluation(
                        score=0.85, feedback="Jetzt gut."
                    )
                eval_call_count["n"] += 1
            return mock_structured

        mock_llm.with_structured_output.side_effect = structured_side_effect

        mock_summary_response = MagicMock()
        mock_summary_response.content = "Zusammenfassung nach Retry"
        mock_llm.invoke.return_value = mock_summary_response

        mock_get_llm.return_value = mock_llm

        # Mock DuckDuckGo
        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "Ergebnis", "href": "https://example.com", "body": "Inhalt"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        graph = create_research_graph()
        result = graph.invoke(_make_initial_state())

        assert result["summary"] == "Zusammenfassung nach Retry"
        assert result["iteration"] == 2  # Two research passes
        assert result["quality_score"] == 0.85

    @patch("nodes.DDGS")
    @patch("nodes._get_llm")
    def test_max_iterations_guardrail(self, mock_get_llm, mock_ddgs_class):
        """Quality always low -> guardrail triggers after max_iterations.

        Expected path: plan -> research -> evaluate -> plan -> research -> evaluate -> summarize
        (with max_iterations=2)
        """
        from graph import create_research_graph
        from nodes import SearchPlan, QualityEvaluation

        mock_llm = MagicMock()

        def structured_side_effect(model_class):
            mock_structured = MagicMock()

            if model_class == SearchPlan:
                mock_structured.invoke.return_value = SearchPlan(
                    search_queries=["query"]
                )
            elif model_class == QualityEvaluation:
                # Always low quality
                mock_structured.invoke.return_value = QualityEvaluation(
                    score=0.2, feedback="Immer noch ungenuegend."
                )
            return mock_structured

        mock_llm.with_structured_output.side_effect = structured_side_effect

        mock_summary_response = MagicMock()
        mock_summary_response.content = "Erzwungene Zusammenfassung"
        mock_llm.invoke.return_value = mock_summary_response

        mock_get_llm.return_value = mock_llm

        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "Ergebnis", "href": "https://example.com", "body": "Inhalt"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        # max_iterations=2
        graph = create_research_graph()
        result = graph.invoke(_make_initial_state(max_iterations=2))

        assert result["summary"] == "Erzwungene Zusammenfassung"
        assert result["iteration"] == 2
        assert result["quality_score"] == 0.2

    @patch("nodes.DDGS")
    @patch("nodes._get_llm")
    def test_checkpointer_persists_state(self, mock_get_llm, mock_ddgs_class):
        """State is persisted via the checkpointer."""
        from graph import create_research_graph, create_checkpointer
        from nodes import SearchPlan, QualityEvaluation

        mock_llm = MagicMock()

        def structured_side_effect(model_class):
            mock_structured = MagicMock()
            if model_class == SearchPlan:
                mock_structured.invoke.return_value = SearchPlan(
                    search_queries=["query"]
                )
            elif model_class == QualityEvaluation:
                mock_structured.invoke.return_value = QualityEvaluation(
                    score=0.9, feedback="Gut."
                )
            return mock_structured

        mock_llm.with_structured_output.side_effect = structured_side_effect

        mock_summary_response = MagicMock()
        mock_summary_response.content = "Checkpoint-Test"
        mock_llm.invoke.return_value = mock_summary_response
        mock_get_llm.return_value = mock_llm

        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "Ergebnis", "href": "https://example.com", "body": "Inhalt"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        checkpointer = create_checkpointer(":memory:")
        graph = create_research_graph(checkpointer=checkpointer)

        thread_id = "test-thread-123"
        config = {"configurable": {"thread_id": thread_id}}

        result = graph.invoke(_make_initial_state(), config=config)

        # State retrievable via checkpointer
        saved_state = graph.get_state(config)
        assert saved_state.values["summary"] == "Checkpoint-Test"
        assert saved_state.values["quality_score"] == 0.9
