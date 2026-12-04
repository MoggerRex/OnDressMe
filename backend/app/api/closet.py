"""Catálogos y clóset de la persona con sesión. Ver docs/base-datos.md, sección 6."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.auth import DbSession, current_person
from app.database.models import Person
from app.schemas.closet import CatalogOut, GarmentCreate, GarmentOut, GarmentUpdate
from app.services import closet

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
) -> list[GarmentOut]:
    garments = closet.list_garments(db, person.id, category, garment_type, favorite, season, style)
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
