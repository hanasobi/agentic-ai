"""
state.py -- AgentState fuer den Multi-Tool-Agenten

Block: Phase 2, Block 2.3 -- Multi-Tool-Agent
"""

from typing import Annotated

from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    query: str
