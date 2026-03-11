"""
output_validator.py -- Output validation with Pydantic

Ensures that the agent's final state contains a valid,
complete result.
"""

import logging

from pydantic import BaseModel, ValidationError, field_validator

logger = logging.getLogger(__name__)


class OutputValidationError(Exception):
    """Raised when the agent output is not valid."""


class IncidentReportOutput(BaseModel):
    """Expected output of the incident response agent."""

    error_category: str
    report: str

    @field_validator("error_category")
    @classmethod
    def valid_category(cls, v: str) -> str:
        allowed = {"oom", "timeout", "unknown"}
        if v.lower() not in allowed:
            raise ValueError(f"Unbekannte Kategorie '{v}'. Erlaubt: {allowed}")
        return v.lower()

    @field_validator("report")
    @classmethod
    def non_empty_report(cls, v: str) -> str:
        if len(v.strip()) < 50:
            raise ValueError(
                f"Report zu kurz ({len(v.strip())} Zeichen, Minimum: 50)"
            )
        return v


def validate_output(state: dict) -> IncidentReportOutput:
    """Validates the final agent state.

    Returns:
        IncidentReportOutput if valid

    Raises:
        OutputValidationError if the state does not meet expectations
    """
    try:
        result = IncidentReportOutput(
            error_category=state.get("error_category", ""),
            report=state.get("report", ""),
        )
        logger.debug("[GUARDRAIL] Output OK: category=%s", result.error_category)
        return result
    except ValidationError as exc:
        msg = f"Output-Validierung fehlgeschlagen: {exc}"
        logger.warning("[GUARDRAIL] Output: %s", msg)
        raise OutputValidationError(msg) from exc
