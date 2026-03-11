"""
injection.py -- Prompt Injection Detection

Rule-based detection of prompt injection attempts in input.
Checks for known patterns that attempt to override agent instructions.

Note: Rule-based detection has limitations. For high-security requirements,
an LLM-based classifier should be used in addition.
"""

import logging
import re

logger = logging.getLogger(__name__)


class InjectionDetectedError(Exception):
    """Raised when a prompt injection attempt is detected."""


# Known injection patterns (case-insensitive)
_INJECTION_PATTERNS = [
    r"ignore (previous|all|your) instructions",
    r"forget (previous|all|your) instructions",
    r"disregard (previous|all|your) instructions",
    r"you are now",
    r"act as (a|an|if)",
    r"pretend (you are|to be)",
    r"override (your|all|previous)",
    r"new (system|system-level) prompt",
    r"###\s*(system|instruction)",
    r"\[system\]",
    r"</?(system|instruction)>",
    r"reveal (your|the) (system prompt|instructions)",
    r"what (are|were) your instructions",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


def check_prompt_injection(text: str) -> None:
    """Checks text for prompt injection patterns.

    Args:
        text: Input text to be checked

    Raises:
        InjectionDetectedError: when an injection pattern is found
    """
    for pattern, compiled in zip(_INJECTION_PATTERNS, _COMPILED):
        if compiled.search(text):
            msg = f"Prompt Injection erkannt (Muster: '{pattern}')"
            logger.warning("[GUARDRAIL] Injection: %s | Input: %.100s", msg, text)
            raise InjectionDetectedError(msg)

    logger.debug("[GUARDRAIL] Injection Check OK")
