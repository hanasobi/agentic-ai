"""
main.py -- Entry point for Block 3.2

Compares two LangGraph patterns on 10 incident test cases:
  Pattern A -- Single-Agent (bind_tools + ToolNode)
  Pattern C -- Handoff      (fixed pipeline)

Output: Comparison table with correctness, LLM calls, steps, quality

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

import logging

from dotenv import load_dotenv

from handoff_graph import create_handoff_graph
from single_agent import create_single_agent
from evaluation.evaluator import evaluate_approach, print_comparison_table

load_dotenv()
logging.basicConfig(level=logging.WARNING)


def main() -> None:
    print("=" * 65)
    print("Block 3.2 -- Handoff & Evaluation")
    print("Vergleich: Handoff (Pattern C) vs. Single-Agent (Pattern A)")
    print("Testfaelle: 10 (5x OOM, 5x Timeout)")
    print("=" * 65)

    handoff_graph = create_handoff_graph()
    single_agent = create_single_agent()

    all_results: dict = {}

    print("\n[1/2] Handoff-Pattern (feste Pipeline) ...")
    all_results["Handoff"] = evaluate_approach("Handoff", handoff_graph, verbose=True)

    print("\n[2/2] Single-Agent (bind_tools + ToolNode) ...")
    all_results["Single-Agent"] = evaluate_approach("Single-Agent", single_agent, verbose=True)

    print_comparison_table(all_results)


if __name__ == "__main__":
    main()
