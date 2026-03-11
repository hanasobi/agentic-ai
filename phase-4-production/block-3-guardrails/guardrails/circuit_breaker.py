"""
circuit_breaker.py -- Circuit Breaker as LangChain callback

Detects infinite loops: when the same node is called more than
max_repeats times, CircuitBreakerError is raised.

Usage:
    cb = CircuitBreakerHandler(max_repeats=3)
    graph.invoke(state, config={"callbacks": [cb]})
"""

import logging

from langchain_core.callbacks import BaseCallbackHandler

logger = logging.getLogger(__name__)


class CircuitBreakerError(Exception):
    """Raised when a node is called too many times (infinite loop)."""


class CircuitBreakerHandler(BaseCallbackHandler):
    """LangChain callback that detects and interrupts infinite loops.

    Counts how often each chain name is called. If a name exceeds
    max_repeats, CircuitBreakerError is raised.
    """

    # Nodes we intentionally ignore (LLM calls, parsers, etc.)
    _IGNORE_PREFIXES = ("ChatAnthropic", "PydanticToolsParser", "RunnableSequence")

    def __init__(self, max_repeats: int = 3) -> None:
        super().__init__()
        self.max_repeats = max_repeats
        self._counts: dict[str, int] = {}

    def reset(self) -> None:
        self._counts.clear()

    def on_chain_start(self, serialized: dict | None, inputs: dict, **kwargs) -> None:
        if not serialized:
            return
        name = serialized.get("name", "") or (serialized.get("id") or ["unknown"])[-1]

        # Ignore LLM calls and parsers, only count graph nodes
        if any(name.startswith(p) for p in self._IGNORE_PREFIXES):
            return

        self._counts[name] = self._counts.get(name, 0) + 1
        count = self._counts[name]

        if count > self.max_repeats:
            msg = f"Circuit Breaker: '{name}' {count}x aufgerufen (max: {self.max_repeats})"
            logger.warning("[GUARDRAIL] %s", msg)
            raise CircuitBreakerError(msg)

        logger.debug("[GUARDRAIL] Circuit Breaker: '%s' = %dx", name, count)
