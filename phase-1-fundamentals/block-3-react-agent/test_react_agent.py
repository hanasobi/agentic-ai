"""
Tests for Block 1.3: ReAct Agent

Tests:
- Tools (Calculator, Wikipedia)
- ReAct loop logic (with mocked LLM client)
- Guardrails (max_steps)
- Error handling
"""

import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass

from models import ToolRegistry, ToolCall, ToolResult, AgentStep


# =============================================================================
# Tests: Calculator Tool
# =============================================================================

class TestCalculatorTool:
    """Tests for the calculator tool."""

    def test_simple_addition(self):
        from tools import calculator
        assert calculator("2 + 3") == "5"

    def test_multiplication(self):
        from tools import calculator
        assert calculator("42 * 17") == "714"

    def test_division(self):
        from tools import calculator
        assert calculator("100 / 4") == "25.0"

    def test_complex_expression(self):
        from tools import calculator
        assert calculator("357588 * 0.386102") == str(357588 * 0.386102)

    def test_invalid_expression(self):
        from tools import calculator
        result = calculator("abc")
        assert "Fehler" in result


# =============================================================================
# Tests: Wikipedia Tool
# =============================================================================

class TestWikipediaTool:
    """Tests for the Wikipedia tool (mocked)."""

    @patch("tools.wikipedia")
    def test_successful_search(self, mock_wiki):
        mock_wiki.summary.return_value = "Deutschland ist ein Staat in Mitteleuropa."
        from tools import wikipedia_search
        result = wikipedia_search("Deutschland")
        assert "Deutschland" in result
        mock_wiki.summary.assert_called_once()

    @patch("tools.wikipedia")
    def test_disambiguation_error(self, mock_wiki):
        from wikipedia.exceptions import DisambiguationError
        mock_wiki.summary.side_effect = DisambiguationError(
            "Python", ["Python (Programmiersprache)", "Python (Schlange)"]
        )
        from tools import wikipedia_search
        result = wikipedia_search("Python")
        # Should not crash, but return a helpful message instead
        assert isinstance(result, str)

    @patch("tools.wikipedia")
    def test_page_not_found(self, mock_wiki):
        from wikipedia.exceptions import PageError
        mock_wiki.summary.side_effect = PageError("xyznonexistent")
        from tools import wikipedia_search
        result = wikipedia_search("xyznonexistent")
        assert isinstance(result, str)


# =============================================================================
# Tests: Tool Registry Setup
# =============================================================================

class TestToolRegistrySetup:
    """Tests for create_tool_registry()."""

    def test_registry_has_two_tools(self):
        from tools import create_tool_registry
        registry = create_tool_registry()
        definitions = registry.get_tool_definitions()
        assert len(definitions) == 2

    def test_registry_has_calculator(self):
        from tools import create_tool_registry
        registry = create_tool_registry()
        names = {d["name"] for d in registry.get_tool_definitions()}
        assert "calculator" in names

    def test_registry_has_wikipedia(self):
        from tools import create_tool_registry
        registry = create_tool_registry()
        names = {d["name"] for d in registry.get_tool_definitions()}
        assert "wikipedia_search" in names

    def test_calculator_execution(self):
        from tools import create_tool_registry
        registry = create_tool_registry()
        result = registry.execute(ToolCall(name="calculator", parameters={"expression": "1+1"}))
        assert result.success is True
        assert result.result == "2"


# =============================================================================
# Helpers: Mock objects for the LLM client
# =============================================================================

def _make_text_response(text: str):
    """Creates a mock response with text (stop_reason='end_turn')."""
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.stop_reason = "end_turn"
    response.content = [block]
    return response


def _make_tool_use_response(tool_name: str, tool_input: dict, tool_use_id: str = "toolu_123"):
    """Creates a mock response with tool call (stop_reason='tool_use')."""
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = tool_name
    tool_block.input = tool_input
    tool_block.id = tool_use_id
    response = MagicMock()
    response.stop_reason = "tool_use"
    response.content = [tool_block]
    return response


# =============================================================================
# Tests: ReAct-Agent Loop
# =============================================================================

class TestReActAgent:
    """Tests for the ReAct loop logic."""

    def _create_agent(self, mock_client, max_steps=10):
        from agent import ReActAgent
        from tools import create_tool_registry
        registry = create_tool_registry()
        return ReActAgent(
            client=mock_client,
            tool_registry=registry,
            system_prompt="Du bist ein hilfreicher Assistent.",
            max_steps=max_steps,
        )

    def test_direct_answer_no_tool(self):
        """LLM answers directly without tool usage."""
        mock_client = MagicMock()
        mock_client.messages.create.return_value = _make_text_response("Berlin ist die Hauptstadt.")

        agent = self._create_agent(mock_client)
        result = agent.run("Was ist die Hauptstadt von Deutschland?")

        assert "Berlin" in result
        assert mock_client.messages.create.call_count == 1

    def test_single_tool_call(self):
        """LLM calls a tool, receives result, then answers."""
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            _make_tool_use_response("calculator", {"expression": "42 * 17"}),
            _make_text_response("42 mal 17 ist 714."),
        ]

        agent = self._create_agent(mock_client)
        result = agent.run("Was ist 42 mal 17?")

        assert "714" in result
        assert mock_client.messages.create.call_count == 2

    def test_multi_step_tool_calls(self):
        """LLM calls multiple tools sequentially."""
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            _make_tool_use_response("wikipedia_search", {"query": "Deutschland Fläche"}, "toolu_1"),
            _make_tool_use_response("calculator", {"expression": "357588 * 0.386102"}, "toolu_2"),
            _make_text_response("Die Fläche beträgt ca. 138.066 Quadratmeilen."),
        ]

        agent = self._create_agent(mock_client)
        with patch("tools.wikipedia") as mock_wiki:
            mock_wiki.summary.return_value = "Deutschland hat eine Fläche von 357.588 km²."
            result = agent.run("Wie groß ist Deutschland in Quadratmeilen?")

        assert mock_client.messages.create.call_count == 3
        assert isinstance(result, str)

    def test_max_steps_guardrail(self):
        """Agent aborts after max_steps."""
        mock_client = MagicMock()
        # LLM keeps calling a tool repeatedly, never answers
        mock_client.messages.create.return_value = _make_tool_use_response(
            "calculator", {"expression": "1+1"}
        )

        agent = self._create_agent(mock_client, max_steps=3)
        result = agent.run("Endlosschleife")

        assert mock_client.messages.create.call_count == 3
        assert "Maximale" in result or "max" in result.lower()

    def test_tool_error_handled(self):
        """When a tool throws an error, the agent continues."""
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            _make_tool_use_response("calculator", {"expression": "invalid!!!"}),
            _make_text_response("Entschuldigung, ich konnte das nicht berechnen."),
        ]

        agent = self._create_agent(mock_client)
        result = agent.run("Berechne invalid!!!")

        # Agent should not crash
        assert isinstance(result, str)
        assert mock_client.messages.create.call_count == 2

    def test_steps_are_logged(self):
        """Agent logs each step as an AgentStep."""
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [
            _make_tool_use_response("calculator", {"expression": "2+2"}),
            _make_text_response("2 plus 2 ist 4."),
        ]

        agent = self._create_agent(mock_client)
        agent.run("Was ist 2+2?")

        assert len(agent.steps) >= 1
        step = agent.steps[0]
        assert isinstance(step, AgentStep)
        assert step.action is not None
        assert step.action.name == "calculator"
