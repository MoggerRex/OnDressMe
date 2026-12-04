"""Jobs largos (GPU): estado para el cliente y endpoints internos para los workers.

Los jobs se crean desde su función: POST /api/avatar, PUT /api/garments/{uuid}/photos,
POST /api/outfits/jobs. Aquí solo se consultan y, del lado de los workers, se reportan.
"""

import hmac
import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import FileResponse

from app.api import files
from app.api.auth import DbSession, current_person, optional_account
from app.core.config import settings
from app.database.models import Account, Person
from app.schemas.jobs import JobCreated, JobInput, JobState, WorkerProgress, WorkerResult
from app.schemas.outfits import OutfitSuggestionRequest
from app.services import job_effects, private_files
from app.services.errors import ApiError
from app.services.job_manager import jobs

router = APIRouter(prefix="/api", tags=["jobs"])
TERMINAL_STATUSES = {"completed", "failed"}
OUTPUT_NAME = re.compile(r"^[a-z0-9_]{1,40}\.(glb|npz|webp|png|json)$")


def _owner(state: JobState) -> str | None:
    return (state.input.model_extra or {}).get("account")


@router.post("/outfits/jobs", response_model=JobCreated, status_code=202)
def create_outfit_job(request: OutfitSuggestionRequest, person: Annotated[Person, Depends(current_person)]) -> JobCreated:
    """Pide al worker sugerencias de outfits con prendas del clóset (el worker aún no está implementado)."""
    state = jobs.create("outfit", JobInput(
        profile_id=str(person.uuid), account=str(person.account.uuid),
        wardrobe_item_ids=[str(g) for g in request.garments], preferences=request.preferences,
    ))
    return JobCreated(job_id=state.job_id, status=state.status)


@router.get("/jobs/{job_id}", response_model=JobState)
def get_job(job_id: str, account: Annotated[Account | None, Depends(optional_account)]) -> JobState:
    """Un job con dueño solo lo ve su dueño (para los demás no existe)."""
    state = jobs.get(job_id)
    owner = _owner(state) if state else None
    if state is None or (owner is not None and (account is None or str(account.uuid) != owner)):
        raise ApiError(404, "Job not found")
    return state


# --- Solo workers (token; nunca publicar por el túnel) ----------------------------------------------


def require_worker_token(x_worker_token: str | None = Header(default=None)) -> None:
    # Obligatorio: estos endpoints entregan fotos de cuerpo. Sin token configurado, nadie entra.
    if not settings.internal_worker_token:
        raise ApiError(503, "INTERNAL_WORKER_TOKEN is not configured")
    if not hmac.compare_digest((x_worker_token or "").encode(), settings.internal_worker_token.encode()):
        raise ApiError(401, "Invalid worker token")


Worker = [Depends(require_worker_token)]


def _get_open_job(job_id: str) -> JobState:
    """Job existente y aún no terminado; los workers no pueden reabrir un job cerrado."""
    state = jobs.get(job_id)
    if state is None:
        raise ApiError(404, "Job not found")
    if state.status in TERMINAL_STATUSES:
        raise ApiError(409, f"Job already {state.status}")
    return state


@router.post("/internal/jobs/{job_id}/progress", response_model=JobState, dependencies=Worker)
def report_job_progress(job_id: str, progress: WorkerProgress) -> JobState:
    """El worker toma el job (queued → running) y reporta avance."""
    _get_open_job(job_id)
    jobs.update(job_id, "running", progress=progress)
    return jobs.get(job_id)


@router.get("/internal/jobs/{job_id}/inputs/{index}", response_class=FileResponse, dependencies=Worker)
def download_input(job_id: str, index: int) -> FileResponse:
    """Foto de entrada de un job privado (avatar, prenda). Solo mientras el job está abierto."""
    state = _get_open_job(job_id)
    refs = state.input.asset_refs
    if (state.input.model_extra or {}).get("storage") != "private" or not 0 <= index < len(refs):
        raise ApiError(404, "Input not found")
    return files.send(refs[index], cache="no-store")


@router.put("/internal/jobs/{job_id}/outputs/{name}", status_code=status.HTTP_204_NO_CONTENT, dependencies=Worker)
async def upload_output(job_id: str, name: str, request: Request) -> None:
    """El worker sube un resultado (model.glb, base.npz, front_crop.webp...) como cuerpo de la petición."""
    output_dir = (_get_open_job(job_id).input.model_extra or {}).get("output_dir")
    if not output_dir or not OUTPUT_NAME.match(name):
        raise ApiError(422, "Invalid output name")
    limit = settings.max_model_mb * 1024 * 1024
    target = private_files.target(f"{output_dir}/{name}")
    partial = target.with_suffix(target.suffix + ".part")
    size = 0
    with partial.open("wb") as handle:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                handle.close()
                partial.unlink(missing_ok=True)
                raise ApiError(413, f"File larger than {settings.max_model_mb} MB")
            handle.write(chunk)
    partial.replace(target)  # el archivo aparece completo o no aparece


@router.post("/internal/jobs/{job_id}/result", response_model=JobState, dependencies=Worker)
def report_job_result(job_id: str, result: WorkerResult, db: DbSession) -> JobState:
    state = _get_open_job(job_id)
    # Primero la base (avatar/prenda listos, fotos borradas); si falla, el job sigue abierto y el worker puede reintentar.
    job_effects.finish(db, job_id, state.kind, state.input, result.status, result.result,
                       result.error.code if result.error else None)
    if db is not None:
        db.commit()
    jobs.update(job_id, result.status, result.result, result.error)
    return jobs.get(job_id)


