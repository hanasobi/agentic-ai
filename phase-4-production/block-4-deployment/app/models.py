"""
models.py -- Pydantic request/response models for the Incident API

Separates API schema from internal agent logic:
  IncidentRequest  -- POST /incidents payload
  JobResponse      -- Immediate response to POST (job_id, status)
  JobStatus        -- Enum for all possible job states
  JobResult        -- GET /incidents/{job_id} full result
"""

from enum import Enum

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class IncidentRequest(BaseModel):
    incident: str = Field(
        ...,
        description="Incident-Beschreibung, z.B. 'ALERT: api-server OOMKilled'",
        min_length=5,
        max_length=2000,
    )
    log_path: str = Field(
        default="logs/oom.log",
        description="Relativer Pfad zur Log-Datei (relativ zum Agenten-Verzeichnis)",
    )


class JobResponse(BaseModel):
    """Immediate response to POST /incidents -- job has been accepted."""

    job_id: str
    status: JobStatus
    message: str


class JobResult(BaseModel):
    """Full result for GET /incidents/{job_id}."""

    job_id: str
    status: JobStatus

    # Only set when status == COMPLETED
    error_category: str | None = None
    report: str | None = None
    step_count: int | None = None
    llm_calls: int | None = None

    # Only set when status == FAILED
    error: str | None = None
