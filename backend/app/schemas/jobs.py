"""Modelos de jobs. Deben coincidir con shared/contracts/job.schema.json
(lo verifica app/tests/test_job_contract.py)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


JobKind = Literal["avatar", "garment_3d", "garment_fit", "outfit"]
JobStatus = Literal["queued", "running", "completed", "failed"]


class OutfitJobRequest(BaseModel):
    profile_id: str = Field(min_length=1)
    wardrobe_item_ids: list[str] = Field(default_factory=list)
    preferences: dict[str, Any] = Field(default_factory=dict)


class JobProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: str = Field(min_length=1)
    percent: int = Field(ge=0, le=100)


class JobInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    profile_id: str | None = None
    asset_refs: list[str] = Field(default_factory=list)


class JobResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    asset_refs: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


class JobError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    detail: str


class JobCreated(BaseModel):
    job_id: str
    status: JobStatus


class JobState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    kind: JobKind
    status: JobStatus
    progress: JobProgress | None = None
    input: JobInput = Field(default_factory=JobInput)
    result: JobResult | None = None
    error: JobError | None = None
    created_at: datetime
    updated_at: datetime


class WorkerProgress(JobProgress):
    """Cuerpo de POST /api/internal/jobs/{job_id}/progress. Pasa el job a `running`."""


class WorkerResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["completed", "failed"]
    result: JobResult | None = None
    error: JobError | None = None
