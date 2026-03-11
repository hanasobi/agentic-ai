"""
suite.py -- GuardrailSuite: Central entry point

Combines all guardrails and wraps graph.invoke() with:
  1. Input check (Prompt Injection)
  2. Process check (Circuit Breaker via Callback, Budget via recursion_limit)
  3. Output check (Pydantic validation)
  4. Logging of all guardrail triggers
"""

import logging
from dataclasses import dataclass, field

from langgraph.errors import GraphRecursionError

from .budget import BudgetConfig, BudgetExceededError, check_budget
from .circuit_breaker import CircuitBreakerError, CircuitBreakerHandler
from .hitl import HumanGate
from .injection import InjectionDetectedError, check_prompt_injection
from .output_validator import OutputValidationError, validate_output

logger = logging.getLogger(__name__)


@dataclass
class GuardrailSuite:
    """Combines all guardrails for a LangGraph agent.

    Args:
        budget:              Budget configuration (max_steps, max_llm_calls)
        circuit_breaker_max: Max repetitions of a node (0 = disabled)
        enable_injection_validation: Enable prompt injection check
        enable_output_validation: Validate output with Pydantic
        hitl_keywords:       Keywords that trigger HITL (None = disabled)
    """

    budget: BudgetConfig = field(default_factory=BudgetConfig)
    circuit_breaker_max: int = 3
    enable_injection_validation: bool = True
    enable_output_validation: bool = True
    hitl_keywords: list[str] | None = None

    def run(self, graph, initial_state: dict) -> dict:
        """Runs the graph with all guardrails applied.

        Raises:
            InjectionDetectedError:  on prompt injection in input
            BudgetExceededError:     on exceeding step/LLM-call limits
            CircuitBreakerError:     on infinite loops
            OutputValidationError:   on invalid output
            HumanDeniedError:        when HITL confirmation is denied
        """

        # ------------------------------------------------------------------
        # 1. Input guardrail: Prompt Injection
        # ------------------------------------------------------------------
        if self.enable_injection_validation:
            incident = initial_state.get("incident", "")
            check_prompt_injection(incident)

        # ------------------------------------------------------------------
        # 2. HITL: Check incident for critical actions
        # ------------------------------------------------------------------
        if self.hitl_keywords is not None:
            gate = HumanGate(self.hitl_keywords)
            gate.check(
                action=initial_state.get("incident", ""),
                context="Incident wird an Agenten weitergeleitet",
            )

        # ------------------------------------------------------------------
        # 3. Process guardrails: Circuit Breaker + recursion_limit
        # ------------------------------------------------------------------
        callbacks = []
        if self.circuit_breaker_max > 0:
            cb_handler = CircuitBreakerHandler(self.circuit_breaker_max)
            callbacks.append(cb_handler)

        config = {
            "callbacks": callbacks,
            "recursion_limit": self.budget.max_steps * 3,  # buffer for sub-chains
        }

        try:
            final_state = graph.invoke(initial_state, config=config)
        except GraphRecursionError as exc:
            msg = f"Recursion-Limit ({self.budget.max_steps * 3}) erreicht"
            logger.warning("[GUARDRAIL] Budget (recursion): %s", msg)
            raise BudgetExceededError(msg) from exc

        # ------------------------------------------------------------------
        # 4. Post-run budget check
        # ------------------------------------------------------------------
        check_budget(final_state, self.budget)

        # ------------------------------------------------------------------
        # 5. Output guardrail: Pydantic validation
        # ------------------------------------------------------------------
        if self.enable_output_validation:
            validate_output(final_state)

        return final_state
