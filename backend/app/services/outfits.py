"""Reglas de outfits. Ver docs/diccionario-datos.md, sección 6."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.database.models import Garment, Occasion, Outfit, OutfitGarment
from app.schemas.outfits import OutfitCreate, OutfitItemIn, OutfitItemOut, OutfitOut, OutfitUpdate
from app.services import closet, private_files
from app.services.auth import utcnow
from app.services.closet import ClosetError

_LOAD = (
    selectinload(Outfit.occasion),
    selectinload(Outfit.items).selectinload(OutfitGarment.garment).options(*closet._LOAD),
)


def to_out(outfit: Outfit) -> OutfitOut:
    return OutfitOut(
        uuid=outfit.uuid,
        name=outfit.name,
        occasion=outfit.occasion.code if outfit.occasion else None,
        has_image=outfit.image_path is not None,
        items=[
            OutfitItemOut(layer=item.layer, garment=closet.to_out(item.garment))
            for item in outfit.items
            if item.garment.deleted_at is None
        ],
        created_at=outfit.created_at,
        updated_at=outfit.updated_at,
    )


def _occasion(db: Session, code: str | None) -> Occasion | None:
    if code is None:
        return None
    row = db.scalar(select(Occasion).where(Occasion.code == code))
    if row is None:
        raise ClosetError(422, f"Unknown occasion '{code}'")
    return row


def _items(db: Session, person_id: int, items: list[OutfitItemIn]) -> list[OutfitGarment]:
    """La base solo sabe que las prendas existen; aquí se revisa que sean de esta persona y estén activas."""
    uuids = [item.garment for item in items]
    if len(set(uuids)) != len(uuids):
        raise ClosetError(422, "A garment can appear only once in an outfit")
    garments = {
        g.uuid: g
        for g in db.scalars(
            select(Garment).where(Garment.uuid.in_(uuids), Garment.person_id == person_id, Garment.deleted_at.is_(None))
        )
    }
    missing = [str(u) for u in uuids if u not in garments]
    if missing:
        # Mismo mensaje si no existe o si es de otra persona.
        raise ClosetError(422, f"Unknown garment: {', '.join(missing)}")
    return [OutfitGarment(garment=garments[item.garment], layer=item.layer) for item in items]


def list_outfits(db: Session, person_id: int, occasion: str | None = None) -> list[Outfit]:
    query = (
        select(Outfit)
        .where(Outfit.person_id == person_id, Outfit.deleted_at.is_(None))
        .options(*_LOAD)
        .order_by(Outfit.created_at.desc(), Outfit.id.desc())
    )
    if occasion:
        query = query.join(Outfit.occasion).where(Occasion.code == occasion)
    return list(db.scalars(query))


def get_outfit(db: Session, person_id: int, outfit_uuid) -> Outfit:
    outfit = db.scalar(
        select(Outfit)
        .where(Outfit.uuid == outfit_uuid, Outfit.person_id == person_id, Outfit.deleted_at.is_(None))
        .options(*_LOAD)
    )
    if outfit is None:
        raise ClosetError(404, "Outfit not found")
    return outfit


def create_outfit(db: Session, person_id: int, data: OutfitCreate) -> Outfit:
    outfit = Outfit(
        person_id=person_id,
        name=data.name,
        occasion=_occasion(db, data.occasion),
        items=_items(db, person_id, data.items),
    )
    db.add(outfit)
    db.flush()
    return outfit


def update_outfit(db: Session, outfit: Outfit, data: OutfitUpdate) -> Outfit:
    sent = data.model_fields_set
    if "name" in sent:
        if data.name is None:
            raise ClosetError(422, "'name' cannot be null")
        outfit.name = data.name
    if "occasion" in sent:
        outfit.occasion = _occasion(db, data.occasion)
    if "items" in sent:
        if data.items is None:
            raise ClosetError(422, "'items' cannot be null")
        new_items = _items(db, outfit.person_id, data.items)
        # Se reemplaza la lista completa; delete-orphan borra las filas que ya no están.
        outfit.items.clear()
        db.flush()
        outfit.items.extend(new_items)
        # La captura mostraba las prendas anteriores.
        private_files.remove(outfit.image_path)
        outfit.image_path = None
    db.flush()
    return outfit


def delete_outfit(db: Session, outfit: Outfit) -> None:
    """Soft delete. La captura se conserva para poder restaurarlo; se borra con la cuenta."""
    outfit.deleted_at = utcnow()
    db.flush()


def save_image(db: Session, outfit: Outfit, data: bytes) -> None:
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ClosetError(413, f"Image larger than {settings.max_upload_mb} MB")
    extension = private_files.image_extension(data)
    if extension is None:
        raise ClosetError(422, "Use a PNG, JPEG or WebP image")
    # El backend elige el nombre: el del usuario nunca se usa.
    path = f"outfits/{outfit.uuid}.{extension}"
    if outfit.image_path and outfit.image_path != path:
        private_files.remove(outfit.image_path)
    private_files.save(path, data)
    outfit.image_path = path
    db.flush()
