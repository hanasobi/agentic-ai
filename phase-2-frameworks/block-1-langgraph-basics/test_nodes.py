"""
Tests for Block 2.1: Research Agent Nodes

Tests:
- plan_node: Generates search queries from the research question
- research_node: Performs DuckDuckGo search
- evaluate_node: Evaluates source quality via LLM
- summarize_node: Creates summary via LLM
- route_after_evaluation: Routing logic (pure function)

Block: Phase 2, Block 2.1 -- LangGraph Basics & State Management
"""

import pytest
from unittest.mock import MagicMock, patch

from state import ResearchState


# =============================================================================
# Helper: Create test state
# =============================================================================


def _make_state(**overrides) -> ResearchState:
    """Creates a test state with default values."""
    defaults: ResearchState = {
        "query": "Was sind die wichtigsten Entwicklungen bei Agentic AI?",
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
# Tests: plan_node
# =============================================================================


class TestPlanNode:
    """Tests for the planning node."""

    @patch("nodes._get_llm")
    def test_generates_search_queries(self, mock_get_llm):
        """Plan node returns a list of search queries."""
        from nodes import plan_node, SearchPlan

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = SearchPlan(
            search_queries=["Agentic AI 2025", "LLM Agents Entwicklung"]
        )
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state()
        result = plan_node(state)

        assert "search_queries" in result
        assert len(result["search_queries"]) == 2
        assert "Agentic AI 2025" in result["search_queries"]

    @patch("nodes._get_llm")
    def test_returns_at_least_one_query(self, mock_get_llm):
        """Plan node returns at least one search query."""
        from nodes import plan_node, SearchPlan

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = SearchPlan(
            search_queries=["einzelner Suchbegriff"]
        )
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state()
        result = plan_node(state)

        assert len(result["search_queries"]) >= 1

    @patch("nodes._get_llm")
    def test_includes_feedback_on_retry(self, mock_get_llm):
        """When iteration > 0, quality_feedback is included in the prompt."""
        from nodes import plan_node, SearchPlan

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = SearchPlan(
            search_queries=["verbesserte Suche"]
        )
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state(
            iteration=1,
            quality_feedback="Es fehlen konkrete Beispiele fuer Agenten-Frameworks.",
        )
        result = plan_node(state)

        # Verify that the prompt contains the feedback
        call_args = mock_structured.invoke.call_args[0][0]
        prompt_text = call_args if isinstance(call_args, str) else str(call_args)
        assert "Feedback" in prompt_text or "fehlen" in prompt_text

    @patch("nodes._get_llm")
    def test_handles_llm_error(self, mock_get_llm):
        """On LLM error, a fallback search query is returned."""
        from nodes import plan_node

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.side_effect = Exception("API-Fehler")
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state()
        result = plan_node(state)

        assert "search_queries" in result
        assert len(result["search_queries"]) >= 1


# =============================================================================
# Tests: research_node
# =============================================================================


class TestResearchNode:
    """Tests for the research node."""

    @patch("nodes.DDGS")
    def test_performs_search_for_each_query(self, mock_ddgs_class):
        """Performs one search per search query."""
        from nodes import research_node

        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "Ergebnis 1", "href": "https://example.com/1", "body": "Beschreibung 1"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        state = _make_state(search_queries=["Query A", "Query B"])
        result = research_node(state)

        assert mock_ddgs.text.call_count == 2
        assert "sources" in result

    @patch("nodes.DDGS")
    def test_returns_formatted_sources(self, mock_ddgs_class):
        """Results are returned as formatted strings."""
        from nodes import research_node

        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = [
            {"title": "AI Agents", "href": "https://example.com", "body": "Beschreibung"},
        ]
        mock_ddgs_class.return_value = mock_ddgs

        state = _make_state(search_queries=["test query"])
        result = research_node(state)

        assert len(result["sources"]) >= 1
        assert "AI Agents" in result["sources"][0]

    @patch("nodes.DDGS")
    def test_increments_iteration(self, mock_ddgs_class):
        """Iteration is incremented by 1."""
        from nodes import research_node

        mock_ddgs = MagicMock()
        mock_ddgs.text.return_value = []
        mock_ddgs_class.return_value = mock_ddgs

        state = _make_state(search_queries=["test"], iteration=1)
        result = research_node(state)

        assert result["iteration"] == 2

    @patch("nodes.DDGS")
    def test_handles_search_error(self, mock_ddgs_class):
        """Node does not crash on DuckDuckGo error."""
        from nodes import research_node

        mock_ddgs = MagicMock()
        mock_ddgs.text.side_effect = Exception("Rate limit")
        mock_ddgs_class.return_value = mock_ddgs

        state = _make_state(search_queries=["test query"])
        result = research_node(state)

        assert "sources" in result
        assert "iteration" in result

    @patch("nodes.DDGS")
    def test_partial_failure_returns_successful_results(self, mock_ddgs_class):
        """On partial failure, successful results are preserved."""
        from nodes import research_node

        mock_ddgs = MagicMock()
        mock_ddgs.text.side_effect = [
            [{"title": "OK", "href": "https://ok.com", "body": "Gut"}],
            Exception("Fehler"),
        ]
        mock_ddgs_class.return_value = mock_ddgs

        state = _make_state(search_queries=["query1", "query2"])
        result = research_node(state)

        assert len(result["sources"]) == 1
        assert "OK" in result["sources"][0]


# =============================================================================
# Tests: evaluate_node
# =============================================================================


class TestEvaluateNode:
    """Tests for the evaluation node."""

    @patch("nodes._get_llm")
    def test_returns_score_and_feedback(self, mock_get_llm):
        """Returns quality_score and quality_feedback."""
        from nodes import evaluate_node, QualityEvaluation

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = QualityEvaluation(
            score=0.85,
            feedback="Gute Abdeckung der relevanten Aspekte.",
        )
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state(sources=["Quelle 1: AI Agents sind ..."])
        result = evaluate_node(state)

        assert result["quality_score"] == 0.85
        assert "Gute Abdeckung" in result["quality_feedback"]

    @patch("nodes._get_llm")
    def test_low_score_includes_actionable_feedback(self, mock_get_llm):
        """Low score provides actionable feedback."""
        from nodes import evaluate_node, QualityEvaluation

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.return_value = QualityEvaluation(
            score=0.3,
            feedback="Es fehlen Informationen zu konkreten Frameworks.",
        )
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state(sources=["Quelle 1: Kurze Info"])
        result = evaluate_node(state)

        assert result["quality_score"] < 0.7
        assert len(result["quality_feedback"]) > 0

    @patch("nodes._get_llm")
    def test_handles_llm_error(self, mock_get_llm):
        """On LLM error, a low score is returned."""
        from nodes import evaluate_node

        mock_llm = MagicMock()
        mock_structured = MagicMock()
        mock_structured.invoke.side_effect = Exception("API-Fehler")
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _make_state(sources=["Quelle 1"])
        result = evaluate_node(state)

        assert "quality_score" in result
        assert result["quality_score"] == 0.0
        assert "quality_feedback" in result


# =============================================================================
# Tests: summarize_node
# =============================================================================


class TestSummarizeNode:
    """Tests for the summary node."""

    @patch("nodes._get_llm")
    def test_generates_summary(self, mock_get_llm):
        """Returns a non-empty summary."""
        from nodes import summarize_node

        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = "AI-Agenten haben 2025 grosse Fortschritte gemacht."
        mock_llm.invoke.return_value = mock_response
        mock_get_llm.return_value = mock_llm

        state = _make_state(sources=["Quelle 1: AI Agenten ..."])
        result = summarize_node(state)

        assert "summary" in result
        assert len(result["summary"]) > 0

    @patch("nodes._get_llm")
    def test_handles_llm_error(self, mock_get_llm):
        """On LLM error, an error message is returned as summary."""
        from nodes import summarize_node

        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = Exception("API-Fehler")
        mock_get_llm.return_value = mock_llm

        state = _make_state(sources=["Quelle 1"])
        result = summarize_node(state)

        assert "summary" in result
        assert isinstance(result["summary"], str)


# =============================================================================
# Tests: route_after_evaluation (pure logic, no mocking needed)
# =============================================================================


class TestRouteAfterEvaluation:
    """Tests for the routing function after evaluation."""

    def test_high_quality_routes_to_summarize(self):
        """Score >= 0.7 → summarize."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.8, iteration=1)
        assert route_after_evaluation(state) == "summarize"

    def test_low_quality_routes_to_plan(self):
        """Score < 0.7 and iterations remaining -> plan (re-plan)."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.4, iteration=1)
        assert route_after_evaluation(state) == "plan"

    def test_max_iterations_forces_summarize(self):
        """Max iterations reached -> summarize (even with low score)."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.3, iteration=3, max_iterations=3)
        assert route_after_evaluation(state) == "summarize"

    def test_boundary_score_0_7_routes_to_summarize(self):
        """Exactly 0.7 -> summarize (boundary case)."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.7, iteration=1)
        assert route_after_evaluation(state) == "summarize"

    def test_boundary_score_just_below_0_7(self):
        """Just below 0.7 -> plan."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.69, iteration=1)
        assert route_after_evaluation(state) == "plan"

    def test_iteration_equals_max_forces_summarize(self):
        """iteration == max_iterations -> summarize (forced)."""
        from nodes import route_after_evaluation

        state = _make_state(quality_score=0.2, iteration=3, max_iterations=3)
        assert route_after_evaluation(state) == "summarize"
