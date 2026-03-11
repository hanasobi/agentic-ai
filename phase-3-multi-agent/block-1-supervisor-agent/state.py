"""
state.py -- Shared state for the Supervisor system

All sub-agents read from and write to the same IncidentState.

Block: Phase 3, Block 3.1 -- Supervisor Agent
"""

from typing import Literal
from typing_extensions import TypedDict


class IncidentState(TypedDict):
    incident: str        # Incident description (input)
    log_path: str        # Path to log file (relative to simulation/)
    log_analysis: str    # Output from Log Analyst
    error_category: str  # Category: "oom" | "timeout" | "unknown"
    runbook: str         # Output from Runbook Agent
    report: str          # Output from Reporter
    next: str            # Supervisor routing: which agent to call next
    feedback: str        # Feedback loop: request for more input
