"""Outfits de la persona con sesión, y su captura privada. Ver docs/api.md."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.api.auth import DbSession, current_person
from app.database.models import Person
from app.schemas.outfits import OutfitCreate, OutfitOut, OutfitUpdate
from app.services import outfits, private_files
from app.services.closet import ClosetError

router = APIRouter(prefix="/api/outfits", tags=["outfits"])
CurrentPerson = Annotated[Person, Depends(current_person)]
MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def _run(db, action):
    try:
        return action()
    except ClosetError as error:
        db.rollback()
        raise HTTPException(error.status, error.message) from error


def _reload(db, person: Person, outfit) -> OutfitOut:
    db.expire_all()  # vuelve a leer de MySQL: fechas, prendas y orden por capa
    return outfits.to_out(outfits.get_outfit(db, person.id, outfit.uuid))


@router.get("")
def list_outfits(person: CurrentPerson, db: DbSession, occasion: str | None = None) -> list[OutfitOut]:
    return [outfits.to_out(o) for o in outfits.list_outfits(db, person.id, occasion)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_outfit(data: OutfitCreate, person: CurrentPerson, db: DbSession) -> OutfitOut:
    outfit = _run(db, lambda: outfits.create_outfit(db, person.id, data))
    db.commit()
    return _reload(db, person, outfit)


@router.get("/{outfit_uuid}")
def get_outfit(outfit_uuid: UUID, person: CurrentPerson, db: DbSession) -> OutfitOut:
    return outfits.to_out(_run(db, lambda: outfits.get_outfit(db, person.id, outfit_uuid)))


@router.patch("/{outfit_uuid}")
def update_outfit(outfit_uuid: UUID, data: OutfitUpdate, person: CurrentPerson, db: DbSession) -> OutfitOut:
    outfit = _run(db, lambda: outfits.update_outfit(db, outfits.get_outfit(db, person.id, outfit_uuid), data))
    db.commit()
    return _reload(db, person, outfit)


@router.delete("/{outfit_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_outfit(outfit_uuid: UUID, person: CurrentPerson, db: DbSession) -> None:
    _run(db, lambda: outfits.delete_outfit(db, outfits.get_outfit(db, person.id, outfit_uuid)))
    db.commit()


@router.put("/{outfit_uuid}/image", status_code=status.HTTP_204_NO_CONTENT)
async def upload_image(
    outfit_uuid: UUID, person: CurrentPerson, db: DbSession, image: Annotated[UploadFile, File()]
) -> None:
    """Sube o reemplaza la captura del maniquí vestido (PNG, JPEG o WebP)."""
    data = await image.read()
    _run(db, lambda: outfits.save_image(db, outfits.get_outfit(db, person.id, outfit_uuid), data))
    db.commit()


@router.get("/{outfit_uuid}/image", response_class=FileResponse)
def get_image(outfit_uuid: UUID, person: CurrentPerson, db: DbSession) -> Response:
    """Solo el dueño puede verla: muestra su cuerpo. `private` evita que la guarden cachés compartidas."""
    outfit = _run(db, lambda: outfits.get_outfit(db, person.id, outfit_uuid))
    path = private_files.open_path(outfit.image_path)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This outfit has no image")
    return FileResponse(
        path, media_type=MEDIA_TYPES[path.suffix.lstrip(".")], headers={"Cache-Control": "private, max-age=300"}
    )
