"""
report.py -- Markdown report generator and baseline management

Functions:
  - generate_report():   Generate a Markdown report from evaluation results
  - save_baseline():     Save results as a JSON baseline
  - load_baseline():     Load a saved baseline
  - diff_baseline():     Compare current results against a baseline

Block: Phase 4, Block 4.2 -- Evaluation & Testing
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from evaluation.evaluator import EvaluationResult
from evaluation.test_cases import ALL_TEST_CASES


# =============================================================================
# Baseline management
# =============================================================================

def save_baseline(results: list[EvaluationResult], path: Path) -> None:
    """Save evaluation results as a JSON baseline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "results": [r.to_dict() for r in results],
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"Baseline gespeichert: {path}")


def load_baseline(path: Path) -> list[EvaluationResult] | None:
    """Load a saved baseline. Returns None if not found."""
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    return [EvaluationResult.from_dict(r) for r in data["results"]]


def diff_baseline(
    current: list[EvaluationResult],
    baseline: list[EvaluationResult],
    threshold: int = 1,
) -> list[dict]:
    """Compare current results against a baseline.

    Returns a list of regressions: test cases where
    quality_score dropped by >= threshold points.
    """
    baseline_by_id = {r.test_id: r for r in baseline}
    regressions = []

    for curr in current:
        base = baseline_by_id.get(curr.test_id)
        if base is None:
            continue
        delta = curr.quality_score - base.quality_score
        if delta <= -threshold:
            regressions.append({
                "test_id": curr.test_id,
                "baseline_score": base.quality_score,
                "current_score": curr.quality_score,
                "delta": delta,
                "baseline_feedback": base.quality_feedback,
                "current_feedback": curr.quality_feedback,
            })

    return regressions


# =============================================================================
# Report generation
# =============================================================================

def _summary_stats(results: list[EvaluationResult]) -> dict:
    n = len(results)
    if n == 0:
        return {}
    valid = [r for r in results if r.quality_score > 0]
    return {
        "total": n,
        "correct_category": sum(1 for r in results if r.correct_category),
        "has_keyword": sum(1 for r in results if r.has_runbook_keyword),
        "errors": sum(1 for r in results if r.error),
        "avg_quality": sum(r.quality_score for r in valid) / len(valid) if valid else 0,
        "avg_llm_calls": sum(r.llm_calls for r in results) / n,
        "avg_steps": sum(r.step_count for r in results) / n,
    }


def generate_report(
    results: list[EvaluationResult],
    baseline: list[EvaluationResult] | None = None,
    approach_name: str = "Handoff-Agent",
) -> str:
    """Generate a Markdown report from evaluation results."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n = len(ALL_TEST_CASES)
    s = _summary_stats(results)

    lines = [
        f"# Evaluation Report: {approach_name}",
        f"",
        f"**Erstellt:** {now}  ",
        f"**Testfaelle:** {s['total']} (Basis: 10, Erweitert: 10)  ",
        f"",
        f"## Zusammenfassung",
        f"",
        f"| Metrik | Wert |",
        f"|--------|------|",
        f"| Korrekte Kategorie | {s['correct_category']}/{s['total']} |",
        f"| Runbook-Keyword gefunden | {s['has_keyword']}/{s['total']} |",
        f"| Fehler | {s['errors']} |",
        f"| Ø Qualitaet (1-5) | {s['avg_quality']:.2f} |",
        f"| Ø LLM-Calls | {s['avg_llm_calls']:.1f} |",
        f"| Ø Steps | {s['avg_steps']:.1f} |",
        f"",
    ]

    # Breakdown by category
    oom_results = [r for r in results if r.test_id.startswith("oom")]
    to_results = [r for r in results if r.test_id.startswith("timeout")]

    if oom_results and to_results:
        oom_s = _summary_stats(oom_results)
        to_s = _summary_stats(to_results)
        lines += [
            f"## Aufschluesselung nach Kategorie",
            f"",
            f"| Kategorie | Korrekt | Ø Qualitaet | Ø LLM-Calls |",
            f"|-----------|---------|-------------|-------------|",
            f"| OOM ({len(oom_results)} Faelle) | {oom_s['correct_category']}/{len(oom_results)} | {oom_s['avg_quality']:.2f} | {oom_s['avg_llm_calls']:.1f} |",
            f"| Timeout ({len(to_results)} Faelle) | {to_s['correct_category']}/{len(to_results)} | {to_s['avg_quality']:.2f} | {to_s['avg_llm_calls']:.1f} |",
            f"",
        ]

    # Base vs. extended
    base_results = [r for r in results if not r.test_id.endswith(("_06", "_07", "_08", "_09", "_10"))]
    ext_results = [r for r in results if r.test_id.endswith(("_06", "_07", "_08", "_09", "_10"))]

    if base_results and ext_results:
        base_s = _summary_stats(base_results)
        ext_s = _summary_stats(ext_results)
        lines += [
            f"## Basis vs. Erweiterte Testfaelle",
            f"",
            f"| Set | Korrekt | Ø Qualitaet |",
            f"|-----|---------|-------------|",
            f"| Basis (10 Faelle) | {base_s['correct_category']}/{len(base_results)} | {base_s['avg_quality']:.2f} |",
            f"| Erweitert (10 Faelle) | {ext_s['correct_category']}/{len(ext_results)} | {ext_s['avg_quality']:.2f} |",
            f"",
        ]

    # Regression comparison
    if baseline is not None:
        regressions = diff_baseline(results, baseline)
        lines += [
            f"## Regression-Check",
            f"",
        ]
        if regressions:
            lines += [
                f"**{len(regressions)} Regression(en) gefunden** (Qualitaet um >= 1 Punkt gesunken):",
                f"",
                f"| Test-ID | Baseline | Aktuell | Delta | Feedback |",
                f"|---------|----------|---------|-------|----------|",
            ]
            for reg in regressions:
                lines.append(
                    f"| {reg['test_id']} | {reg['baseline_score']} | {reg['current_score']} | {reg['delta']} | {reg['current_feedback']} |"
                )
            lines.append("")
        else:
            lines += [
                f"Keine Regressionen gefunden. Qualitaet stabil gegenueber Baseline.",
                f"",
            ]

    # Detail table
    lines += [
        f"## Einzelergebnisse",
        f"",
        f"| Test-ID | Kategorie OK | Keyword OK | Score | LLM-Calls | Steps | Feedback |",
        f"|---------|-------------|------------|-------|-----------|-------|----------|",
    ]
    for r in sorted(results, key=lambda x: x.test_id):
        cat_ok = "✓" if r.correct_category else "✗"
        kw_ok = "✓" if r.has_runbook_keyword else "✗"
        score = str(r.quality_score) if not r.error else "ERR"
        feedback = r.quality_feedback[:60] + "..." if len(r.quality_feedback) > 60 else r.quality_feedback
        if r.error:
            feedback = r.error[:60]
        lines.append(
            f"| {r.test_id} | {cat_ok} | {kw_ok} | {score} | {r.llm_calls} | {r.step_count} | {feedback} |"
        )

    lines.append("")
    return "\n".join(lines)
