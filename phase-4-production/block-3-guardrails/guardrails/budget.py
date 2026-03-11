"""
budget.py -- Budget limiter for agent runs

Checks after a run whether the agent stayed within the configured
limits for steps and LLM calls.

For mid-run enforcement: use recursion_limit in graph.invoke()
(LangGraph will then abort with GraphRecursionError).
"""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when a budget limit is exceeded."""


@dataclass
class BudgetConfig:
    max_steps: int = 15
    max_llm_calls: int = 10


def check_budget(state: dict, config: BudgetConfig) -> None:
    """Checks whether the state stays within budget limits.

    Raises:
        BudgetExceededError: when steps or llm_calls exceed the limit
    """
    if "step_count" not in state or "llm_calls" not in state:
        missing = [k for k in ("step_count", "llm_calls") if k not in state]
        msg = f"Budget-Check nicht moeglich: fehlende State-Felder {missing}"
        logger.warning("[GUARDRAIL] Budget: %s", msg)
        raise BudgetExceededError(msg)

    steps = state["step_count"]
    llm_calls = state["llm_calls"]

    if steps > config.max_steps:
        msg = f"Schrittlimit ueberschritten: {steps} > {config.max_steps}"
        logger.warning("[GUARDRAIL] Budget: %s", msg)
        raise BudgetExceededError(msg)

    if llm_calls > config.max_llm_calls:
        msg = f"LLM-Call-Limit ueberschritten: {llm_calls} > {config.max_llm_calls}"
        logger.warning("[GUARDRAIL] Budget: %s", msg)
        raise BudgetExceededError(msg)

    logger.debug("[GUARDRAIL] Budget OK: steps=%d, llm_calls=%d", steps, llm_calls)
