"""
state.py -- Shared state for Block 3.2

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

from typing import Annotated, Any
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class IncidentState(TypedDict):
    incident: str        # Incident description (input)
    log_path: str        # Path to log file (relative to simulation/)
    log_analysis: str    # Output from log analyst
    error_category: str  # "oom" | "timeout" | "unknown"
    runbook: str         # Output from runbook agent
    report: str          # Output from reporter
    feedback: str        # Error signal
    llm_calls: int       # Counter for LLM calls (evaluation)
    step_count: int      # Counter for traversed nodes (evaluation)
    # add_messages reducer: ToolNode only appends new messages, does not replace
    # the entire list. Without the reducer, history would be lost after each
    # ToolNode invocation, causing Anthropic 400 errors.
    _messages: Annotated[list[Any], add_messages]
