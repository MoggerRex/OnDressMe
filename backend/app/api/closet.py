"""Catálogos y clóset de la persona con sesión. Ver docs/base-datos.md, sección 6."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from redis.exceptions import RedisError

from app.api import files
from app.api.auth import DbSession, Limit, Offset, current_account, current_person
from app.database.models import Account, Person
from app.schemas.avatar import JobStarted
from app.schemas.closet import CatalogOut, GarmentCreate, GarmentOut, GarmentUpdate
from app.services import closet, garment_media
from app.services.errors import ApiError
from app.services.job_manager import jobs

router = APIRouter(prefix="/api", tags=["closet"])
CurrentPerson = Annotated[Person, Depends(current_person)]


def _run(db, action):
    try:
        return action()
    except closet.ClosetError as error:
        db.rollback()
        raise HTTPException(error.status, error.message) from error


@router.get("/catalog")
def get_catalog(db: DbSession) -> CatalogOut:
    """Público: el frontend lo usa para llenar listas (tipos, tallas, temporadas...)."""
    return closet.catalog(db)


@router.get("/garments")
def list_garments(
    person: CurrentPerson,
    db: DbSession,
    category: str | None = None,
    garment_type: str | None = None,
    favorite: bool | None = None,
    season: str | None = None,
    style: str | None = None,
    limit: Limit = 100,
    offset: Offset = 0,
) -> list[GarmentOut]:
    garments = closet.list_garments(db, person.id, category, garment_type, favorite, season, style, limit, offset)
    return [closet.to_out(g) for g in garments]


@router.post("/garments", status_code=status.HTTP_201_CREATED)
def create_garment(data: GarmentCreate, person: CurrentPerson, db: DbSession) -> GarmentOut:
    garment = _run(db, lambda: closet.create_garment(db, person.id, data))
    db.commit()
    db.refresh(garment)  # trae created_at/updated_at que puso MySQL
    return closet.to_out(garment)


@router.get("/garments/{garment_uuid}")
def get_garment(garment_uuid: UUID, person: CurrentPerson, db: DbSession) -> GarmentOut:
    return closet.to_out(_run(db, lambda: closet.get_garment(db, person.id, garment_uuid)))


@router.patch("/garments/{garment_uuid}")
def update_garment(garment_uuid: UUID, data: GarmentUpdate, person: CurrentPerson, db: DbSession) -> GarmentOut:
    garment = _run(db, lambda: closet.update_garment(db, closet.get_garment(db, person.id, garment_uuid), data))
    db.commit()
    db.refresh(garment)
    return closet.to_out(garment)


@router.delete("/garments/{garment_uuid}")
def delete_garment(garment_uuid: UUID, person: CurrentPerson, db: DbSession) -> dict[str, int]:
    """Soft delete. Devuelve cuántos outfits y publicaciones se vieron afectados."""
    effects = _run(db, lambda: closet.delete_garment(db, closet.get_garment(db, person.id, garment_uuid)))
    db.commit()
    return effects


@router.post("/garments/{garment_uuid}/restore")
def restore_garment(garment_uuid: UUID, person: CurrentPerson, db: DbSession) -> GarmentOut:
    """Deshace el borrado de una prenda."""
    garment = closet.get_garment(db, person.id, garment_uuid, deleted=True)
    closet.restore_garment(garment)
    db.commit()
    db.refresh(garment)
    return closet.to_out(garment)


@router.put("/garments/{garment_uuid}/photos", status_code=status.HTTP_202_ACCEPTED)
async def upload_photos(
    garment_uuid: UUID,
    person: CurrentPerson,
    account: Annotated[Account, Depends(current_account)],
    db: DbSession,
    front: Annotated[UploadFile, File()],
    back: Annotated[UploadFile | None, File()] = None,
) -> JobStarted:
    """Fotos de frente (y espalda, opcional). Con 3D inicia un job; sin 3D quedan como recortes al instante."""
    garment = closet.get_garment(db, person.id, garment_uuid)
    front_data = await files.read_upload(front)
    back_data = await files.read_upload(back) if back is not None else None
    job_input = garment_media.prepare(db, account, garment, front_data, back_data)
    db.commit()
    if job_input is None:
        return JobStarted(job_id=None, status="completed")
    try:
        state = jobs.create("garment_3d", job_input)
    except RedisError as error:
        garment_media.mark_failed(garment, job_input.asset_refs)
        db.commit()
        raise ApiError(503, "The processing queue is not available. Try again later.") from error
    garment.pipeline_info = {"job_id": state.job_id}
    db.commit()
    return JobStarted(job_id=state.job_id, status=state.status)


@router.get("/garments/{garment_uuid}/{kind}", response_class=FileResponse)
def get_media(garment_uuid: UUID, kind: Literal["front", "back", "model"], person: CurrentPerson, db: DbSession) -> FileResponse:
    """Recorte de frente o espalda (WebP) o modelo 3D (GLB). Solo el dueño."""
    garment = closet.get_garment(db, person.id, garment_uuid)
    path = {"front": garment.front_crop_path, "back": garment.back_crop_path, "model": garment.model_path}[kind]
    return files.send(path)
