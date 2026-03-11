"""
agent.py -- Agent runner for the FastAPI service

Loads the Phase 3 agent (handoff_graph) and the Phase 4 guardrails
and exposes run_incident() as a simple function.

Design decision: agent initialization at module import (once),
not per request -- LangGraph graph compilation is expensive.
"""

import logging
import sys
from pathlib import Path

# Load Phase 3 agent and Phase 4 guardrails
_ROOT = Path(__file__).parent.parent.parent.parent  # agentic-ai/
_PHASE3 = _ROOT / "phase-3-multi-agent/block-2-handoff-evaluation"
_GUARDRAILS = _ROOT / "phase-4-production/block-3-guardrails"

sys.path.insert(0, str(_PHASE3))
sys.path.insert(0, str(_GUARDRAILS))

from guardrails import BudgetConfig, GuardrailSuite  # noqa: E402
from handoff_graph import create_handoff_graph  # noqa: E402

logger = logging.getLogger(__name__)

# Compile graph once (not per request)
_graph = create_handoff_graph()

# Default guardrail configuration for production
_DEFAULT_SUITE = GuardrailSuite(
    budget=BudgetConfig(max_steps=15, max_llm_calls=10),
    circuit_breaker_max=5,
    enable_injection_validation=True,
    enable_output_validation=True,
    hitl_keywords=None,  # no HITL in API mode (would block)
)


def run_incident(incident: str, log_path: str) -> dict:
    """Run the agent for an incident.

    Args:
        incident:  Incident description
        log_path:  Relative path to the log file

    Returns:
        Final agent state with error_category, report, step_count, llm_calls

    Raises:
        Exception: Guardrail errors (InjectionDetectedError, BudgetExceededError, etc.)
    """
    initial_state = {
        "incident": incident,
        "log_path": log_path,
        "log_analysis": "",
        "error_category": "",
        "runbook": "",
        "report": "",
        "feedback": "",
        "llm_calls": 0,
        "step_count": 0,
        "_messages": [],
    }

    logger.info("Agent-Run gestartet: incident=%r", incident[:80])
    result = _DEFAULT_SUITE.run(_graph, initial_state)
    logger.info(
        "Agent-Run abgeschlossen: category=%s, steps=%d, llm_calls=%d",
        result.get("error_category"),
        result.get("step_count", 0),
        result.get("llm_calls", 0),
    )
    return result
