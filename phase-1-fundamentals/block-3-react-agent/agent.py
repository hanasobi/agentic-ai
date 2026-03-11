"""
agent.py – ReAct Agent Loop Logic

Implements the ReAct loop (Think → Act → Observe) without a framework,
directly against the Anthropic API.

Block: Phase 1, Block 1.3 – Building an Agent
"""

import logging
from typing import Any

from models import ToolRegistry, ToolCall, AgentStep

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """\
Du bist ein hilfreicher Assistent mit Zugriff auf Tools.

Regeln:
- Wenn du eine Berechnung durchfuehren musst, nutze IMMER das calculator-Tool. Rechne niemals im Kopf.
- Wenn du Fakten, Zahlen oder Hintergrundinformationen brauchst, nutze das wikipedia_search-Tool.
- Wenn du alle Informationen hast, gib eine klare, praezise Antwort.
- Wenn ein Tool einen Fehler zurueckgibt, erklaere das dem Nutzer.
"""


class ReActAgent:
    """
    ReAct Agent: Alternates between Reasoning and Acting.

    The loop:
        1. LLM call with tools → LLM decides: tool or answer?
        2. Tool call? → Execute tool, return result, continue at 1.
        3. Text answer? → Done.
        4. Max steps reached? → Abort (guardrail).
    """

    def __init__(
        self,
        client: Any,
        tool_registry: ToolRegistry,
        system_prompt: str = SYSTEM_PROMPT,
        max_steps: int = 10,
        model: str = "claude-haiku-4-5-20251001",
    ):
        self.client = client
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.max_steps = max_steps
        self.model = model
        self.steps: list[AgentStep] = []

    def run(self, user_query: str) -> str:
        """
        Executes the ReAct loop.

        Args:
            user_query: The user's question.

        Returns:
            The final answer as a string.
        """
        messages = [{"role": "user", "content": user_query}]
        tool_definitions = self.tool_registry.get_tool_definitions()

        logger.info(f"Start: '{user_query}' (max {self.max_steps} steps)")

        for step_num in range(self.max_steps):
            # --- LLM call: Think + Act ---
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=self.system_prompt,
                messages=messages,
                tools=tool_definitions,
            )

            # --- Direct answer (no tool) → done ---
            if response.stop_reason == "end_turn":
                answer = self._extract_text(response)
                logger.info(f"Step {step_num}: Finale Antwort")
                return answer

            # --- Tool call → execute and return result ---
            if response.stop_reason == "tool_use":
                tool_use_block = next(
                    b for b in response.content if b.type == "tool_use"
                )

                tool_call = ToolCall(
                    name=tool_use_block.name,
                    parameters=tool_use_block.input,
                )

                # Execute tool
                tool_result = self.tool_registry.execute(tool_call)

                # Log step
                step = AgentStep(
                    step_number=step_num,
                    action=tool_call,
                    observation=str(tool_result.result) if tool_result.success else tool_result.error,
                )
                self.steps.append(step)

                logger.info(
                    f"Step {step_num}: {tool_call.name}({tool_call.parameters}) "
                    f"→ {step.observation}"
                )

                # Continue conversation: assistant response + tool result
                messages.append({"role": "assistant", "content": response.content})
                messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": tool_use_block.id,
                        "content": str(tool_result.result) if tool_result.success else f"Fehler: {tool_result.error}",
                    }],
                })

        # Guardrail: Maximum step count reached
        logger.warning(f"Maximale Schrittanzahl ({self.max_steps}) erreicht!")
        return f"Maximale Schrittanzahl ({self.max_steps}) erreicht – Agent abgebrochen."

    @staticmethod
    def _extract_text(response) -> str:
        """Extracts the text from an LLM response."""
        for block in response.content:
            if block.type == "text":
                return block.text
        return ""
