"""
main.py -- Interactive terminal loop for the MLflow analysis agent

Starts the MCP client, builds the graph, and waits for user input.
Conversation history is preserved across multiple questions (multi-turn).

Prerequisites:
    kubectl port-forward svc/mlflow 5000:5000 -n <namespace>
    export MLFLOW_TRACKING_URI=http://localhost:5000
    export ANTHROPIC_API_KEY=...

Usage:
    python main.py

Block: Phase 5, Block 5.2 -- MLflow Analysis Agent
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from graph import create_agent

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Path to the MCP server (Block 5.1) -- relative to this file
MCP_SERVER_PATH = (
    Path(__file__).parent.parent / "block-1-mlflow-mcp-server" / "server.py"
).resolve()

# sys.executable: the same Python interpreter currently running.
# Ensures the server subprocess uses the same venv environment
# (mlflow, mcp must be installed).
PYTHON = sys.executable

# Thread ID for the local session -- same ID = conversation continues
THREAD_ID = "local-session"


async def main():
    logger.info("MCP-Server: %s", MCP_SERVER_PATH)
    logger.info("Python: %s", PYTHON)
    logger.info("MLFLOW_TRACKING_URI: %s", os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))

    # Start MCP client -- the server runs as a subprocess for the entire session
    client = MultiServerMCPClient(
        {
            "mlflow": {
                "command": PYTHON,
                "args": [str(MCP_SERVER_PATH)],
                "transport": "stdio",
                # No 'env' needed: subprocess inherits MLFLOW_TRACKING_URI from the parent process
            }
        }
    )

    tools = await client.get_tools()
    logger.info("Tools geladen (%d): %s", len(tools), [t.name for t in tools])

    graph = create_agent(tools)
    config = {"configurable": {"thread_id": THREAD_ID}}

    print("\nMLflow Agent. 'exit' zum Beenden.\n")

    while True:
        try:
            query = input("Frage: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBeende Agent.")
            break

        if not query or query.lower() in ("exit", "quit"):
            break

        result = await graph.ainvoke(
            {"messages": [HumanMessage(content=query)]},
            config=config,
        )

        answer = result["messages"][-1].content
        print(f"\nAgent: {answer}\n")


if __name__ == "__main__":
    asyncio.run(main())
