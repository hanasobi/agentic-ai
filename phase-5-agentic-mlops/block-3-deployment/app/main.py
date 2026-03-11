"""
main.py -- FastAPI server for the MLflow analysis agent

Endpoints:
    POST /chat                    Ask a question (session_id + query)
    DELETE /sessions/{session_id} Delete conversation history of a session
    GET  /health                  Liveness check

Session management:
    Each session_id has its own conversation history (SQLite, persistent).
    Sessions do not expire automatically -- use DELETE to reset manually.

Block: Phase 5, Block 5.3 -- Cluster deployment
"""

import logging
from contextlib import asynccontextmanager

import aiosqlite
from fastapi import FastAPI, HTTPException
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import BaseModel

from agent import DB_PATH, create_graph, run_agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    session_id: str
    query: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Agent is created once at startup. AsyncSqliteSaver manages the DB connection."""
    logger.info("Agent wird initialisiert ...")
    async with AsyncSqliteSaver.from_conn_string(DB_PATH) as checkpointer:
        graph = await create_graph(checkpointer)
        app.state.graph = graph
        logger.info("Agent bereit.")
        yield
    logger.info("Datenbankverbindung geschlossen.")


app = FastAPI(title="MLflow Agent", lifespan=lifespan)


@app.post("/chat")
async def chat(req: ChatRequest) -> dict:
    """Sends a question to the MLflow agent.

    The session_id separates conversations -- same ID continues the history.
    """
    answer = await run_agent(app.state.graph, req.query, req.session_id)
    return {"session_id": req.session_id, "answer": answer}


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str) -> dict:
    """Deletes the conversation history of a session.

    Note: Sessions do not expire automatically. Without explicit deletion
    the SQLite checkpoints grow indefinitely.
    """
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM checkpoints WHERE thread_id = ?", (session_id,))
            await db.execute("DELETE FROM writes WHERE thread_id = ?", (session_id,))
            await db.commit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"session_id": session_id, "status": "deleted"}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
