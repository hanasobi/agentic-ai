"""
main.py -- Evaluation pipeline for Block 4.2

Workflow:
  1. Load handoff agent from Phase 3
  2. Run evaluation on 20 test cases
  3. Load baseline (if available) and perform regression check
  4. Generate and save Markdown report
  5. Optional: save current results as new baseline

Flags:
  --save-baseline    Save current results as new baseline
  --no-extended      Use only the 10 base test cases

Block: Phase 4, Block 4.2 -- Evaluation & Testing
"""

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Local evaluation package takes precedence; Phase 3 only for handoff_graph
_BLOCK = Path(__file__).parent
_PHASE3 = Path(__file__).parent.parent.parent / "phase-3-multi-agent/block-2-handoff-evaluation"
sys.path.insert(0, str(_PHASE3))
sys.path.insert(0, str(_BLOCK))

from handoff_graph import create_handoff_graph  # noqa: E402

from evaluation.evaluator import evaluate  # noqa: E402
from evaluation.report import generate_report, load_baseline, save_baseline  # noqa: E402
from evaluation.test_cases import ALL_TEST_CASES, BASE_TEST_CASES  # noqa: E402

logging.basicConfig(level=logging.WARNING)

BASELINE_PATH = Path(__file__).parent / "baseline" / "baseline.json"
REPORTS_DIR = Path(__file__).parent / "reports"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluation-Pipeline Block 4.2")
    parser.add_argument(
        "--save-baseline",
        action="store_true",
        help="Aktuelle Ergebnisse als neue Baseline speichern",
    )
    parser.add_argument(
        "--no-extended",
        action="store_true",
        help="Nur die 10 Basis-Testfaelle verwenden",
    )
    args = parser.parse_args()

    test_cases = BASE_TEST_CASES if args.no_extended else ALL_TEST_CASES

    print(f"Block 4.2 -- Evaluation & Testing")
    print(f"Testfaelle: {len(test_cases)}")
    print("=" * 60)

    # Create agent
    graph = create_handoff_graph()

    # Evaluate
    print("\nEvaluiere Handoff-Agent...")
    results = evaluate("Handoff-Agent", graph, test_cases=test_cases, verbose=True)

    # Load baseline
    baseline = load_baseline(BASELINE_PATH)
    if baseline:
        print(f"\nBaseline geladen: {BASELINE_PATH}")
    else:
        print("\nKeine Baseline gefunden (erster Lauf).")

    # Generate report
    report_md = generate_report(results, baseline=baseline)

    # Save report
    REPORTS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = REPORTS_DIR / f"eval-report-{timestamp}.md"
    report_path.write_text(report_md, encoding="utf-8")
    print(f"\nReport gespeichert: {report_path}")

    # Save baseline
    if args.save_baseline:
        save_baseline(results, BASELINE_PATH)

    # Print summary to console
    print("\n" + "=" * 60)
    n = len(results)
    correct = sum(1 for r in results if r.correct_category)
    keyword = sum(1 for r in results if r.has_runbook_keyword)
    valid = [r for r in results if r.quality_score > 0]
    avg_q = sum(r.quality_score for r in valid) / len(valid) if valid else 0
    print(f"Korrekte Kategorie:  {correct}/{n}")
    print(f"Runbook-Keyword:     {keyword}/{n}")
    print(f"Ø Qualitaet (1-5):  {avg_q:.2f}")
    print(f"Fehler:              {sum(1 for r in results if r.error)}")
    print("=" * 60)

    if baseline:
        from evaluation.report import diff_baseline
        regressions = diff_baseline(results, baseline)
        if regressions:
            print(f"\n REGRESSION: {len(regressions)} Testfall/Testfaelle verschlechtert!")
            for reg in regressions:
                print(f"  {reg['test_id']}: {reg['baseline_score']} -> {reg['current_score']} ({reg['delta']:+d})")
        else:
            print("\nKeine Regressionen gegenueber Baseline.")


if __name__ == "__main__":
    main()
