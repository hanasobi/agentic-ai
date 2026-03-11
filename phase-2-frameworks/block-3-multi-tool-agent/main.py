"""
main.py -- Entry point for the multi-tool agent

Starts the MCP client, builds the graph, and runs a sample query.

Usage:
    python main.py

Block: Phase 2, Block 2.3 -- Multi-Tool-Agent
"""

import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from graph import create_agent
from tools import create_report

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Paths relative to this file
MCP_SERVER_PATH = (
    Path(__file__).parent.parent / "block-2-mcp-server" / "server.py"
).resolve()

MCP_ROOT_DIR = Path(__file__).parent.parent.parent.resolve()


async def run_agent(query: str) -> str:
    """Start the MCP client and run the agent.

    Args:
        query: The query to send to the agent.

    Returns:
        Final response from the agent.
    """
    tavily_tool = TavilySearchResults(max_results=3)

    client = MultiServerMCPClient(
        {
            "filesystem": {
                "command": "python",
                "args": [str(MCP_SERVER_PATH)],
                "transport": "stdio",
                "env": {"MCP_ROOT_DIR": str(MCP_ROOT_DIR)},
            }
        }
    )
    mcp_tools = await client.get_tools()
    logger.info("MCP-Tools geladen: %s", [t.name for t in mcp_tools])

    all_tools = mcp_tools + [tavily_tool, create_report]
    logger.info("Alle Tools (%d): %s", len(all_tools), [t.name for t in all_tools])

    graph = create_agent(all_tools)

    result = await graph.ainvoke(
        {
            "messages": [HumanMessage(content=query)],
            "query": query,
        }
    )

    final_message = result["messages"][-1]
    return final_message.content


async def main():
    query = (
        "Was ist LangGraph? Suche zuerst in den lokalen Projektdateien, "
        "dann im Web falls noetig. Erstelle am Ende einen strukturierten Bericht."
    )
    logger.info("Anfrage: %s", query)

    answer = await run_agent(query)

    print("\n" + "=" * 60)
    print(answer)
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
