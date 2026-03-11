"""
Tests for the base components from agent_anatomy.py

The ToolRegistry is already functional and can be tested.
The agent classes are skeletons and will be completed in Block 1.3.
"""

import pytest
from agent_anatomy import ToolRegistry, ToolCall, ToolResult


# =============================================================================
# Fixture: Tool registry with example tools
# =============================================================================

def dummy_calculator(expression: str) -> str:
    """Simple calculator for tests."""
    try:
        return str(eval(expression))  # Only for tests! Do not use in production.
    except Exception as e:
        raise ValueError(f"Ungültiger Ausdruck: {expression}")


def dummy_lookup(term: str) -> str:
    """Simple lookup for tests."""
    data = {
        "python": "Eine Programmiersprache, erstellt von Guido van Rossum.",
        "mlops": "Praktiken für Deployment und Maintenance von ML in Produktion.",
    }
    return data.get(term.lower(), f"Kein Eintrag gefunden für: {term}")


@pytest.fixture
def registry() -> ToolRegistry:
    """Creates a ToolRegistry with two example tools."""
    reg = ToolRegistry()
    reg.register(
        name="calculator",
        description="Berechnet mathematische Ausdrücke.",
        parameters_schema={
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Mathematischer Ausdruck"}
            },
            "required": ["expression"],
        },
        func=dummy_calculator,
    )
    reg.register(
        name="lookup",
        description="Schlägt einen Begriff nach.",
        parameters_schema={
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "Suchbegriff"}
            },
            "required": ["term"],
        },
        func=dummy_lookup,
    )
    return reg


# =============================================================================
# Tests: ToolRegistry
# =============================================================================

class TestToolRegistry:
    """Tests for the ToolRegistry class."""

    def test_register_and_list_tools(self, registry: ToolRegistry):
        """Tools are correctly registered and returned as definitions."""
        definitions = registry.get_tool_definitions()
        assert len(definitions) == 2
        names = {d["name"] for d in definitions}
        assert names == {"calculator", "lookup"}

    def test_tool_definitions_have_required_fields(self, registry: ToolRegistry):
        """Each tool definition has name, description, and input_schema."""
        for definition in registry.get_tool_definitions():
            assert "name" in definition
            assert "description" in definition
            assert "input_schema" in definition

    def test_execute_calculator_success(self, registry: ToolRegistry):
        """Calculator tool returns correct results."""
        result = registry.execute(ToolCall(name="calculator", parameters={"expression": "2 + 3"}))
        assert result.success is True
        assert result.result == "5"

    def test_execute_lookup_success(self, registry: ToolRegistry):
        """Lookup tool returns correct results."""
        result = registry.execute(ToolCall(name="lookup", parameters={"term": "Python"}))
        assert result.success is True
        assert "Programmiersprache" in result.result

    def test_execute_unknown_tool(self, registry: ToolRegistry):
        """Unknown tools return an error but do not raise an exception."""
        result = registry.execute(ToolCall(name="nonexistent", parameters={}))
        assert result.success is False
        assert "Unbekanntes Tool" in result.error

    def test_execute_tool_with_error(self, registry: ToolRegistry):
        """Tool errors are caught and returned as ToolResult."""
        result = registry.execute(
            ToolCall(name="calculator", parameters={"expression": "invalid_expression"})
        )
        assert result.success is False
        assert result.error is not None


# =============================================================================
# Tests: Data structures
# =============================================================================

class TestDataStructures:
    """Tests for ToolCall, ToolResult, AgentStep."""

    def test_tool_call_creation(self):
        """ToolCall can be created."""
        tc = ToolCall(name="test", parameters={"key": "value"})
        assert tc.name == "test"
        assert tc.parameters == {"key": "value"}

    def test_tool_result_defaults(self):
        """ToolResult has sensible defaults."""
        tr = ToolResult(tool_name="test", result="ok")
        assert tr.success is True
        assert tr.error is None

    def test_tool_result_error(self):
        """ToolResult can represent an error."""
        tr = ToolResult(tool_name="test", result=None, success=False, error="Timeout")
        assert tr.success is False
        assert tr.error == "Timeout"
