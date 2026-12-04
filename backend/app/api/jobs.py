from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile

from app.core.config import settings
from app.schemas.jobs import (
    JobCreated,
    JobInput,
    JobState,
    OutfitJobRequest,
    WorkerProgress,
    WorkerResult,
)
from app.services.job_manager import JobManager
from app.services.storage.files import save_upload

router = APIRouter(prefix="/api", tags=["jobs"])
jobs = JobManager()


@router.post("/avatar/jobs", response_model=JobCreated, status_code=202)
def create_avatar_job(profile_id: str, image: UploadFile = File(...)) -> JobCreated:
    job_id = str(uuid4())
    relative_path = save_upload(image, job_id)
    state = jobs.create("avatar", JobInput(profile_id=profile_id, asset_refs=[relative_path]), job_id=job_id)
    return JobCreated(job_id=state.job_id, status=state.status)


@router.post("/outfits/jobs", response_model=JobCreated, status_code=202)
def create_outfit_job(request: OutfitJobRequest) -> JobCreated:
    state = jobs.create("outfit", JobInput(**request.model_dump()))
    return JobCreated(job_id=state.job_id, status=state.status)


@router.get("/jobs/{job_id}", response_model=JobState)
def get_job(job_id: str) -> JobState:
    state = jobs.get(job_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return state


TERMINAL_STATUSES = {"completed", "failed"}


def require_worker_token(x_worker_token: str | None = Header(default=None)) -> None:
    if settings.internal_worker_token and x_worker_token != settings.internal_worker_token:
        raise HTTPException(status_code=401, detail="Invalid worker token")


def _get_open_job(job_id: str) -> JobState:
    """Job existente y aún no terminado; los workers no pueden reabrir un job cerrado."""
    state = jobs.get(job_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if state.status in TERMINAL_STATUSES:
        raise HTTPException(status_code=409, detail=f"Job already {state.status}")
    return state


@router.post(
    "/internal/jobs/{job_id}/progress",
    response_model=JobState,
    dependencies=[Depends(require_worker_token)],
)
def report_job_progress(job_id: str, progress: WorkerProgress) -> JobState:
    """El worker toma el job (queued → running) y reporta avance."""
    _get_open_job(job_id)
    jobs.update(job_id, "running", progress=progress)
    return jobs.get(job_id)


@router.post(
    "/internal/jobs/{job_id}/result",
    response_model=JobState,
    dependencies=[Depends(require_worker_token)],
)
def report_job_result(job_id: str, result: WorkerResult) -> JobState:
    _get_open_job(job_id)
    jobs.update(job_id, result.status, result.result, result.error)
    return jobs.get(job_id)
