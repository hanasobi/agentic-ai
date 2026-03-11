"""
main.py -- Block 4.1: Observability & Tracing with LangSmith

Important: The agent from Phase 3 is imported unchanged.
LangSmith tracing requires NO code changes to the agent --
only environment variables and RunnableConfig on the invoke() call.

Environment variables (.env):
  LANGSMITH_TRACING=true
  LANGSMITH_API_KEY=ls__...
  LANGSMITH_PROJECT=block-4-1-observability

Block: Phase 4, Block 4.1 -- Observability & Tracing
"""

import logging
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.runnables import RunnableConfig

# Import Phase 3 agent unchanged (no code changes needed)
PHASE3_DIR = Path(__file__).parent.parent.parent / "phase-3-multi-agent/block-2-handoff-evaluation"
sys.path.insert(0, str(PHASE3_DIR))

from handoff_graph import create_handoff_graph           # noqa: E402
from evaluation.test_cases import TEST_CASES             # noqa: E402

load_dotenv()
logging.basicConfig(level=logging.WARNING)

# Alert thresholds
ALERT_MAX_STEPS = 10
ALERT_MAX_LLM_CALLS = 6


def _initial_state(tc: dict) -> dict:
    return {
        "incident": tc["incident"],
        "log_path": tc["log_path"],
        "log_analysis": "",
        "error_category": "",
        "runbook": "",
        "report": "",
        "feedback": "",
        "llm_calls": 0,
        "step_count": 0,
        "_messages": [],
    }


def _check_alerts(tc_id: str, state: dict) -> None:
    """Check thresholds and print warnings."""
    steps = state.get("step_count", 0)
    calls = state.get("llm_calls", 0)
    if steps > ALERT_MAX_STEPS:
        print(f"  ALERT [{tc_id}] step_count={steps} > {ALERT_MAX_STEPS}")
    if calls > ALERT_MAX_LLM_CALLS:
        print(f"  ALERT [{tc_id}] llm_calls={calls} > {ALERT_MAX_LLM_CALLS}")


def main() -> None:
    print("=" * 65)
    print("Block 4.1 -- Observability & Tracing")
    print("Traces werden automatisch an LangSmith gesendet.")
    print("=" * 65)

    graph = create_handoff_graph()
    results = []

    for tc in TEST_CASES:
        # RunnableConfig: metadata and tags for LangSmith
        # The graph itself is unaware of this -- it operates normally.
        config = RunnableConfig(
            run_name=f"incident-{tc['id']}",
            metadata={
                "test_id": tc["id"],
                "pattern": "handoff",
                "expected_category": tc["expected_category"],
                "block": "4.1",
            },
            tags=["handoff", "phase-4", tc["expected_category"]],
        )

        print(f"\n[{tc['id']}] {tc['incident'][:65]}...")

        try:
            state = graph.invoke(_initial_state(tc), config=config)
            _check_alerts(tc["id"], state)

            ok = state.get("error_category") == tc["expected_category"]
            results.append({
                "id": tc["id"],
                "correct": ok,
                "steps": state.get("step_count", 0),
                "llm_calls": state.get("llm_calls", 0),
                "error": "",
            })
            print(
                f"  {'OK  ' if ok else 'FAIL'} "
                f"Kat={state.get('error_category'):8s} "
                f"Steps={state.get('step_count')} "
                f"LLM-Calls={state.get('llm_calls')}"
            )

        except Exception as exc:
            results.append({"id": tc["id"], "correct": False, "steps": 0, "llm_calls": 0, "error": str(exc)})
            print(f"  FEHLER: {exc}")

    # Summary
    ok_runs = [r for r in results if not r["error"]]
    print("\n" + "=" * 65)
    print("ZUSAMMENFASSUNG")
    print("=" * 65)
    print(f"Runs:           {len(results)} ({len(ok_runs)} OK, {len(results) - len(ok_runs)} Fehler)")
    if ok_runs:
        print(f"Korrekte Kat.:  {sum(r['correct'] for r in ok_runs)}/{len(ok_runs)}")
        print(f"Ø Steps:        {sum(r['steps'] for r in ok_runs) / len(ok_runs):.1f}")
        print(f"Ø LLM-Calls:    {sum(r['llm_calls'] for r in ok_runs) / len(ok_runs):.1f}")
    print("\nTraces sichtbar unter: https://smith.langchain.com")


if __name__ == "__main__":
    main()
