"""
state.py -- AgentState fuer den MLflow-Analyse-Agenten

Block: Phase 5, Block 5.2 -- MLflow Analysis Agent
"""

from typing import Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
