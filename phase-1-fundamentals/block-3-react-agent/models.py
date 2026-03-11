"""
models.py – Gemeinsame Datenstrukturen fuer den ReAct-Agent

Enthaelt ToolCall, ToolResult, AgentStep und ToolRegistry.
Diese Strukturen werden von agent.py und tools.py importiert.

Block: Phase 1, Block 1.3 – Einen Agent bauen
"""

from typing import Any
from dataclasses import dataclass


@dataclass
class ToolCall:
    """Repraesentiert einen Tool-Aufruf durch das LLM."""
    name: str
    parameters: dict[str, Any]


@dataclass
class ToolResult:
    """Repraesentiert das Ergebnis eines Tool-Aufrufs."""
    tool_name: str
    result: Any
    success: bool = True
    error: str | None = None


@dataclass
class AgentStep:
    """Ein einzelner Schritt im Agenten-Loop – fuer Logging/Tracing."""
    step_number: int
    thought: str | None = None
    action: ToolCall | None = None
    observation: str | None = None


class ToolRegistry:
    """
    Verwaltet die verfuegbaren Tools fuer den Agenten.

    Jedes Tool hat:
    - einen Namen (str)
    - eine Beschreibung (str) – entscheidend fuer die Tool-Auswahl durch das LLM
    - ein JSON-Schema fuer die Parameter (dict)
    - eine Implementierung (callable)
    """

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(self, name: str, description: str, parameters_schema: dict, func: callable):
        """Registriert ein neues Tool."""
        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters_schema,
            "function": func,
        }

    def execute(self, tool_call: ToolCall) -> ToolResult:
        """Fuehrt ein Tool aus und gibt das Ergebnis zurueck."""
        if tool_call.name not in self._tools:
            return ToolResult(
                tool_name=tool_call.name,
                result=None,
                success=False,
                error=f"Unbekanntes Tool: {tool_call.name}"
            )
        try:
            func = self._tools[tool_call.name]["function"]
            result = func(**tool_call.parameters)
            return ToolResult(tool_name=tool_call.name, result=result)
        except Exception as e:
            return ToolResult(
                tool_name=tool_call.name,
                result=None,
                success=False,
                error=str(e)
            )

    def get_tool_definitions(self) -> list[dict]:
        """
        Gibt die Tool-Definitionen im Format der LLM-API zurueck.
        Diese werden an das LLM uebergeben, damit es weiss, welche Tools verfuegbar sind.
        """
        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters"],
            }
            for tool in self._tools.values()
        ]
