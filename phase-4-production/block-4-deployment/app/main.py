"""
main.py -- FastAPI service for the Incident Agent

Endpoints:
  POST /incidents          -- Create a new incident job (async)
  GET  /incidents/{job_id} -- Query job status and result
  GET  /health             -- Liveness check

Async job pattern:
  POST immediately returns a job_id (status=pending).
  The agent runs in the background (~10-30 seconds).
  The client polls GET until status=completed or failed.

In production: job tracking in Redis, workers via Celery.
In demo mode: in-memory dict (lost on restart).

Block: Phase 4, Block 4.4 -- Deployment & Operations
"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from .agent import run_incident
from .models import IncidentRequest, JobResponse, JobResult, JobStatus

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory job store (demo)
# In production: Redis or similar
# ---------------------------------------------------------------------------
jobs: dict[str, JobResult] = {}


# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Incident-Agent API gestartet")
    yield
    logger.info("Incident-Agent API gestoppt")


app = FastAPI(
    title="Incident Agent API",
    description="REST-Interface fuer den SRE-Incident-Agenten (Phase 4, Block 4.4)",
    version="1.0.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Background task: run the agent
# ---------------------------------------------------------------------------

async def _run_agent_task(job_id: str, incident: str, log_path: str) -> None:
    """Runs as an asyncio task in the background."""
    jobs[job_id] = JobResult(job_id=job_id, status=JobStatus.RUNNING)

    try:
        # run_incident is synchronous (LangGraph/LLM calls are blocking)
        # Therefore run in a thread pool to avoid blocking the event loop
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, run_incident, incident, log_path)

        jobs[job_id] = JobResult(
            job_id=job_id,
            status=JobStatus.COMPLETED,
            error_category=result.get("error_category"),
            report=result.get("report"),
            step_count=result.get("step_count"),
            llm_calls=result.get("llm_calls"),
        )
        logger.info("Job %s abgeschlossen: %s", job_id, result.get("error_category"))

    except Exception as exc:
        jobs[job_id] = JobResult(
            job_id=job_id,
            status=JobStatus.FAILED,
            error=f"{type(exc).__name__}: {exc}",
        )
        logger.error("Job %s fehlgeschlagen: %s", job_id, exc)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/incidents", response_model=JobResponse, status_code=202)
async def create_incident(request: IncidentRequest) -> JobResponse:
    """Submit a new incident for analysis.

    Returns a job_id immediately. Query status via GET /incidents/{job_id}.
    HTTP 202 Accepted: request accepted, processing is still in progress.
    """
    job_id = str(uuid.uuid4())
    jobs[job_id] = JobResult(job_id=job_id, status=JobStatus.PENDING)

    # Start agent in the background
    asyncio.create_task(
        _run_agent_task(job_id, request.incident, request.log_path)
    )

    logger.info("Job %s angelegt fuer: %r", job_id, request.incident[:60])
    return JobResponse(
        job_id=job_id,
        status=JobStatus.PENDING,
        message="Incident angenommen. Status unter GET /incidents/{job_id} abrufbar.",
    )


@app.get("/incidents/{job_id}", response_model=JobResult)
async def get_incident(job_id: str) -> JobResult:
    """Query job status and result.

    Possible status values:
      pending   -- Job is waiting to be executed
      running   -- Agent is currently running
      completed -- Agent finished, result available
      failed    -- Error (guardrail, timeout, etc.)
    """
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' nicht gefunden")
    return jobs[job_id]


@app.get("/health")
async def health() -> dict:
    """Liveness check for load balancer and container orchestration."""
    return {"status": "ok", "jobs_tracked": len(jobs)}
