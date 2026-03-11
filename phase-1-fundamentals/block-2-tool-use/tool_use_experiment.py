"""
tool_use_experiment.py – Tool Use Step by Step

This script demonstrates the complete tool use flow with the Anthropic API:
    1. Define a tool (using a simple ToolRegistry)
    2. Send an LLM call with tool definitions
    3. Parse the response: Did the LLM invoke a tool?
    4. Execute the tool locally
    5. Send the result back to the LLM
    6. Receive the final answer

The ToolRegistry and ToolCall are defined directly here (self-contained).
In Block 1.3 they are reused in the ReAct agent.

Prerequisites:
    pip install anthropic
    export ANTHROPIC_API_KEY="sk-..."

Block: Phase 1, Block 1.2 – Tool Use
"""

from typing import Any
from dataclasses import dataclass

import anthropic


# =============================================================================
# Data structures for Tool Use
# =============================================================================

@dataclass
class ToolCall:
    """Represents a tool call made by the LLM."""
    name: str
    parameters: dict[str, Any]


@dataclass
class ToolResult:
    """Represents the result of a tool call."""
    tool_name: str
    result: Any
    success: bool = True
    error: str | None = None


class ToolRegistry:
    """
    Manages the available tools for the agent.

    Each tool has:
    - a name (str)
    - a description (str) – crucial for tool selection by the LLM
    - a JSON schema for the parameters (dict)
    - an implementation (callable)
    """

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(self, name: str, description: str, parameters_schema: dict, func: callable):
        """Registers a new tool."""
        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters_schema,
            "function": func,
        }

    def execute(self, tool_call: ToolCall) -> ToolResult:
        """Executes a tool and returns the result."""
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
        Returns the tool definitions in the format expected by the LLM API.
        These are passed to the LLM so it knows which tools are available.
        """
        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters"],
            }
            for tool in self._tools.values()
        ]


# =============================================================================
# Step 1: Define and register the tool
# =============================================================================

print("=" * 60)
print("SCHRITT 1: Tool definieren")
print("=" * 60)

registry = ToolRegistry()


def calculator(expression: str) -> str:
    """Evaluates a mathematical expression."""
    try:
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Fehler: {e}"

def adder(a: int, b: int) -> str:
    """Adds two numbers."""
    return str(a + b)


registry.register(
    name="calculator",
    description=(
        "Berechnet mathematische Ausdruecke. Nimmt einen String wie "
        "'42 + 17' oder '6 / 3' entgegen und gibt das numerische "
        "Ergebnis zurueck. Nutze dieses Tool fuer alle Berechnungen ausser fuer Additionen."
    ),
    parameters_schema={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Der mathematische Ausdruck, z.B. '42 + 17'",
            }
        },
        "required": ["expression"],
    },
    func=calculator,
)

registry.register(
    name="adder",
    description=(
        "Addiert zwei Zahlen a und b und gibt die Summe zurueck. "
        "Nutze dieses Tool fuer Additionen."
    ),
    parameters_schema={
        "type": "object",
        "properties": {
            "a": {
                "type": "number",
                "description": "Der Wert von a, z.B. 42",
            },
            "b": {
                "type": "number",
                "description": "Der Wert von b, z.B. 3",
            }
        },
        "required": ["a", "b"],
    },
    func=adder,
)

tool_definitions = registry.get_tool_definitions()
print(f"Registrierte Tools: {[t['name'] for t in tool_definitions]}")
print(f"Tool-Definition fuer die API:")
for tool in tool_definitions:
    print(f"  name: {tool['name']}")
    print(f"  description: {tool['description'][:60]}...")
    print(f"  input_schema: {tool['input_schema']}")
print()

# =============================================================================
# Step 2: First LLM call with tools
# =============================================================================

print("=" * 60)
print("SCHRITT 2: LLM-Call mit Tool-Definitionen")
print("=" * 60)

client = anthropic.Anthropic()  # Reads ANTHROPIC_API_KEY from environment

user_query = "Was ist 42 + 13?"
print(f"User-Frage: {user_query}")
print()

# State: The messages list is the minimal state of this experiment.
# It contains the entire conversation history between user and LLM.
messages = [{"role": "user", "content": user_query}]

response = client.messages.create(
    model="claude-haiku-4-5-20251001",
    max_tokens=1024,
    tools=tool_definitions,
    messages=messages,
)

# =============================================================================
# Step 3: Analyze the response
# =============================================================================

print("=" * 60)
print("SCHRITT 3: Response analysieren")
print("=" * 60)
print(f"stop_reason: {response.stop_reason}")
print(f"Anzahl Content-Bloecke: {len(response.content)}")
print()

for i, block in enumerate(response.content):
    print(f"  Block {i}: type={block.type}")
    if block.type == "text":
        print(f"    text: {block.text}")
    elif block.type == "tool_use":
        print(f"    tool: {block.name}")
        print(f"    input: {block.input}")
        print(f"    id: {block.id}")
print()

# =============================================================================
# Step 4: Execute the tool
# =============================================================================

print("=" * 60)
print("SCHRITT 4: Tool ausfuehren")
print("=" * 60)

if response.stop_reason == "tool_use":
    # Find the tool use block
    tool_use_block = next(b for b in response.content if b.type == "tool_use")

    # Execute using our ToolRegistry
    tool_call = ToolCall(name=tool_use_block.name, parameters=tool_use_block.input)
    tool_result = registry.execute(tool_call)

    print(f"Tool aufgerufen: {tool_call.name}({tool_call.parameters})")
    print(f"Ergebnis: {tool_result.result}")
    print(f"Erfolgreich: {tool_result.success}")
    print()

    # =================================================================
    # Step 5: Send result back to the LLM
    # =================================================================

    print("=" * 60)
    print("SCHRITT 5: Tool-Ergebnis an LLM senden")
    print("=" * 60)

    # Update state: append the LLM response and the tool result.
    # The LLM needs the complete conversation history
    # to understand the context.
    messages.append({"role": "assistant", "content": response.content})
    messages.append(
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use_block.id,
                    "content": str(tool_result.result),
                }
            ],
        }
    )

    print(f"Sende tool_result mit ID: {tool_use_block.id}")
    print(f"Inhalt: {tool_result.result}")
    print()

    # Second LLM call
    final_response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        tools=tool_definitions,
        messages=messages,
    )

    # =================================================================
    # Step 6: Final answer
    # =================================================================

    print("=" * 60)
    print("SCHRITT 6: Finale Antwort")
    print("=" * 60)

    print(f"stop_reason: {final_response.stop_reason}")
    for block in final_response.content:
        if block.type == "text":
            print(f"Antwort: {block.text}")

else:
    # LLM answered directly (no tool needed)
    print("LLM hat kein Tool verwendet – direkte Antwort:")
    for block in response.content:
        if block.type == "text":
            print(f"Antwort: {block.text}")

print()
print("=" * 60)
print("FERTIG")
print("=" * 60)
