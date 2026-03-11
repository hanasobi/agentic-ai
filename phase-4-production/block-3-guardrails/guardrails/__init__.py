"""
guardrails -- Wiederverwendbares Guardrail-Modul fuer LangGraph-Agenten

Ebenen:
  Input:   InjectionDetectedError (Prompt Injection)
  Process: BudgetExceededError (Steps, LLM-Calls)
           CircuitBreakerError (Endlosschleifen)
  Output:  OutputValidationError (Pydantic-Validierung)
  HITL:    HumanDeniedError (Human-in-the-Loop Gate)

Block: Phase 4, Block 4.3 -- Guardrails & Safety
"""

from .budget import BudgetConfig, BudgetExceededError, check_budget
from .circuit_breaker import CircuitBreakerError, CircuitBreakerHandler
from .injection import InjectionDetectedError, check_prompt_injection
from .output_validator import (
    IncidentReportOutput,
    OutputValidationError,
    validate_output,
)
from .hitl import HumanDeniedError, HumanGate
from .suite import GuardrailSuite

__all__ = [
    "BudgetConfig",
    "BudgetExceededError",
    "check_budget",
    "CircuitBreakerError",
    "CircuitBreakerHandler",
    "InjectionDetectedError",
    "check_prompt_injection",
    "IncidentReportOutput",
    "OutputValidationError",
    "validate_output",
    "HumanDeniedError",
    "HumanGate",
    "GuardrailSuite",
]
