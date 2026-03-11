"""
main.py – Entry point for the ReAct agent

Runs the agent with example queries and displays the
step-by-step execution in the terminal.

Prerequisites:
    pip install anthropic wikipedia
    export ANTHROPIC_API_KEY="sk-..."

Block: Phase 1, Block 1.3 – Building an Agent
"""

import logging
import anthropic

from tools import create_tool_registry
from agent import ReActAgent

# Configure logging: shows each step in the terminal
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)


def run_query(agent: ReActAgent, query: str) -> None:
    """Executes a query and displays the result."""
    print()
    print("=" * 60)
    print(f"QUERY: {query}")
    print("=" * 60)

    # Reset steps
    agent.steps = []

    answer = agent.run(query)

    print()
    print(f"ANTWORT: {answer}")
    print(f"SCHRITTE: {len(agent.steps)}")
    for step in agent.steps:
        print(f"  Step {step.step_number}: {step.action.name}({step.action.parameters}) → {step.observation}")
    print()


def main():
    print("ReAct-Agent – Block 1.2")
    print("=" * 60)

    # Setup
    client = anthropic.Anthropic()
    registry = create_tool_registry()
    agent = ReActAgent(client=client, tool_registry=registry)

    # Query 1: Simple calculation (one tool call)
    run_query(agent, "Was ist 42 * 17?")

    # Query 2: Wikipedia search (one tool call)
    run_query(agent, "Was ist die Hauptstadt von Frankreich laut Wikipedia?")

    # Query 3: Multi-Step (Wikipedia + Calculator)
    run_query(
        agent,
        "Wie gross ist die Flaeche Deutschlands in Quadratmeilen? "
        "Suche zuerst die Flaeche in km² auf Wikipedia und rechne dann um.",
    )


if __name__ == "__main__":
    main()
