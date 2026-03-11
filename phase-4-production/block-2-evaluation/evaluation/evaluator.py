"""
evaluator.py -- Evaluation framework for Block 4.2

Evaluates the handoff agent on 20 test cases.

Metrics:
  - correct_category:      Was the error classified correctly?
  - has_runbook_keyword:   Does the report contain the expected runbook keyword?
  - llm_calls:             Number of LLM calls per run
  - step_count:            Number of nodes traversed
  - quality_score:         LLM-as-judge quality rating (1-5)

Block: Phase 4, Block 4.2 -- Evaluation & Testing
"""

import logging
from dataclasses import dataclass, asdict

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from evaluation.test_cases import ALL_TEST_CASES

logger = logging.getLogger(__name__)


# =============================================================================
# Result data structure
# =============================================================================

@dataclass
class EvaluationResult:
    approach: str
    test_id: str
    correct_category: bool
    has_runbook_keyword: bool
    llm_calls: int
    step_count: int
    quality_score: int      # 1-5 (0 = error)
    quality_feedback: str
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "EvaluationResult":
        return cls(**d)


# =============================================================================
# LLM-as-Judge
# =============================================================================

class QualityJudgment(BaseModel):
    score: int   # 1-5
    feedback: str


def llm_judge(report: str, incident: str, expected_category: str) -> QualityJudgment:
    """Rate report quality using a separate LLM call."""
    llm = ChatAnthropic(model="claude-haiku-4-5-20251001")

    prompt = (
        f"Bewerte den folgenden Incident-Report auf einer Skala von 1-5.\n\n"
        f"Incident: {incident}\n"
        f"Erwartete Kategorie: {expected_category}\n\n"
        f"Report:\n{report}\n\n"
        f"Kriterien:\n"
        f"5 = Vollstaendig, korrekte Kategorie, klare Sofortmassnahmen, keine Halluzinationen\n"
        f"4 = Weitgehend vollstaendig, kleine Luecken\n"
        f"3 = Korrekte Kategorie, aber Massnahmen unklar oder unvollstaendig\n"
        f"2 = Kategorie falsch oder wichtige Infos fehlen\n"
        f"1 = Unbrauchbar (keine Massnahmen, falsche Kategorie, Halluzinationen)\n\n"
        f"Antworte NUR mit score (1-5) und einer kurzen Begruendung (max. 1 Satz)."
    )

    return llm.with_structured_output(QualityJudgment).invoke(
        [HumanMessage(content=prompt)]
    )


# =============================================================================
# Test execution
# =============================================================================

def _build_initial_state(test_case: dict) -> dict:
    return {
        "incident": test_case["incident"],
        "log_path": test_case["log_path"],
        "log_analysis": "",
        "error_category": "",
        "runbook": "",
        "report": "",
        "feedback": "",
        "llm_calls": 0,
        "step_count": 0,
        "_messages": [],
    }


def evaluate(
    approach_name: str,
    graph,
    test_cases: list | None = None,
    verbose: bool = True,
) -> list[EvaluationResult]:
    """Evaluate an agent on the test cases.

    Args:
        approach_name: Name of the approach (for the report)
        graph:         Compiled LangGraph graph
        test_cases:    Test cases (default: ALL_TEST_CASES)
        verbose:       Print progress to console
    """
    if test_cases is None:
        test_cases = ALL_TEST_CASES

    results = []

    for tc in test_cases:
        logger.info("Teste %s auf %s...", approach_name, tc["id"])
        try:
            final_state = graph.invoke(_build_initial_state(tc))

            report = final_state.get("report", "")
            category = final_state.get("error_category", "")

            correct_category = category == tc["expected_category"]
            has_keyword = tc["expected_runbook_keyword"].lower() in report.lower()

            judgment = llm_judge(report, tc["incident"], tc["expected_category"])

            result = EvaluationResult(
                approach=approach_name,
                test_id=tc["id"],
                correct_category=correct_category,
                has_runbook_keyword=has_keyword,
                llm_calls=final_state.get("llm_calls", 0),
                step_count=final_state.get("step_count", 0),
                quality_score=judgment.score,
                quality_feedback=judgment.feedback,
            )

        except Exception as exc:
            logger.error("Fehler bei %s / %s: %s", approach_name, tc["id"], exc)
            result = EvaluationResult(
                approach=approach_name,
                test_id=tc["id"],
                correct_category=False,
                has_runbook_keyword=False,
                llm_calls=0,
                step_count=0,
                quality_score=0,
                quality_feedback="",
                error=str(exc),
            )

        results.append(result)

        if verbose:
            status = "OK  " if (result.correct_category and result.has_runbook_keyword) else "FAIL"
            print(
                f"  [{status}] {tc['id']:12s} "
                f"Kat={result.correct_category!s:5} "
                f"Keyword={result.has_runbook_keyword!s:5} "
                f"Score={result.quality_score} "
                f"LLM-Calls={result.llm_calls} "
                f"Steps={result.step_count}"
                + (f" ERROR: {result.error}" if result.error else "")
            )

    return results
