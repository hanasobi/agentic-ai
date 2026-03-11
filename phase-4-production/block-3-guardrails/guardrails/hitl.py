"""
hitl.py -- Human-in-the-Loop Gate

For certain actions (e.g. deployment, restart) a human must confirm
via console. In production: Slack workflow, approval API.
"""

import logging

logger = logging.getLogger(__name__)


class HumanDeniedError(Exception):
    """Raised when a human denies an action."""


class HumanGate:
    """Blocks critical actions until a human confirms.

    Args:
        trigger_keywords: Words in the input that trigger confirmation.
                          Default: deployment-related keywords.
    """

    DEFAULT_KEYWORDS = [
        "deployment",
        "deploy",
        "restart",
        "neustart",
        "scale down",
        "delete",
        "loeschen",
        "rollback",
    ]

    def __init__(self, trigger_keywords: list[str] | None = None) -> None:
        self.trigger_keywords = [k.lower() for k in (trigger_keywords or self.DEFAULT_KEYWORDS)]

    def check(self, action: str, context: str = "") -> None:
        """Checks whether an action requires human confirmation.

        Args:
            action:  Description of the planned action
            context: Optional context (e.g. incident description)

        Raises:
            HumanDeniedError: when the human denies the action
        """
        action_lower = action.lower()
        triggered_by = next(
            (kw for kw in self.trigger_keywords if kw in action_lower), None
        )

        if triggered_by is None:
            logger.debug("[GUARDRAIL] HITL: keine Bestaetigung noetig fuer '%s'", action[:50])
            return

        logger.warning("[GUARDRAIL] HITL: Bestaetigung erforderlich fuer '%s'", action[:50])

        print(f"\n{'='*60}")
        print("[HUMAN-IN-THE-LOOP] Kritische Aktion erkannt!")
        print(f"  Aktion:    {action}")
        if context:
            print(f"  Kontext:   {context[:200]}")
        print(f"  Ausloeser: Keyword '{triggered_by}'")
        print("=" * 60)

        try:
            response = input("Aktion bestaetigen? (j/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            response = "n"

        if response != "j":
            msg = f"Aktion vom Menschen abgelehnt: '{action}'"
            logger.warning("[GUARDRAIL] HITL: %s", msg)
            raise HumanDeniedError(msg)

        logger.info("[GUARDRAIL] HITL: Aktion bestaetigt: '%s'", action[:50])
