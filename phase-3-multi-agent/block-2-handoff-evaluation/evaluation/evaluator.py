"""
evaluator.py -- Evaluation framework for Block 3.2

Compares two approaches on 10 test cases:
  - Handoff (Pattern C: fixed pipeline)
  - Single-Agent (Pattern A: bind_tools + ToolNode)

Metrics:
  - correct_category: Was the error classified correctly?
  - has_runbook_keyword: Does the report contain the expected runbook keyword?
  - llm_calls: Number of LLM invocations per run
  - step_count: Number of traversed nodes
  - quality_score: LLM-as-judge quality rating (1-5)

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

import logging
from dataclasses import dataclass

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from evaluation.test_cases import TEST_CASES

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


# =============================================================================
# LLM-as-Judge
# =============================================================================

class QualityJudgment(BaseModel):
    score: int   # 1-5
    feedback: str


def llm_judge(report: str, incident: str, expected_category: str) -> QualityJudgment:
    """Evaluates report quality with a separate LLM call.

    Scale:
    5 - Complete, correct category, clear immediate actions, no hallucinations
    4 - Mostly complete, minor gaps
    3 - Correct category, but actions incomplete or unclear
    2 - Wrong category or important information missing
    1 - Unusable (no actions, wrong category, hallucinations)
    """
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
    """Creates the initial state for a test case."""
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


def evaluate_approach(
    approach_name: str,
    graph,
    verbose: bool = True,
) -> list[EvaluationResult]:
    """Evaluates an approach on all 10 test cases."""
    results = []

    for tc in TEST_CASES:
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


# =============================================================================
# Comparison table
# =============================================================================

def print_comparison_table(all_results: dict[str, list[EvaluationResult]]) -> None:
    """Prints a structured comparison table."""
    n = len(TEST_CASES)

    print("\n" + "=" * 65)
    print("EVALUATION-ZUSAMMENFASSUNG")
    print("=" * 65)
    print(f"{'Metrik':<30} " + "  ".join(f"{name:>12}" for name in all_results))
    print("-" * 65)

    for label, key_fn, fmt in [
        ("Korrekte Kategorie",   lambda r: sum(1 for x in r if x.correct_category), lambda v: f"{v}/{n}"),
        ("Runbook-Keyword",      lambda r: sum(1 for x in r if x.has_runbook_keyword), lambda v: f"{v}/{n}"),
        ("Fehler",               lambda r: sum(1 for x in r if x.error), lambda v: str(v)),
        ("Ø LLM-Calls",         lambda r: sum(x.llm_calls for x in r) / len(r), lambda v: f"{v:.1f}"),
        ("Ø Steps",             lambda r: sum(x.step_count for x in r) / len(r), lambda v: f"{v:.1f}"),
        ("Ø Qualitaet (1-5)",   lambda r: sum(x.quality_score for x in r if x.quality_score > 0) / max(1, sum(1 for x in r if x.quality_score > 0)), lambda v: f"{v:.1f}"),
    ]:
        values = {name: key_fn(results) for name, results in all_results.items()}
        row = f"{label:<30} " + "  ".join(f"{fmt(v):>12}" for v in values.values())
        print(row)

    print("=" * 65)
