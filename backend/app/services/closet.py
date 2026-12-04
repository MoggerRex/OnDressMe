"""Reglas del clóset. Ver docs/diccionario-datos.md, secciones 5 a 7."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    Category,
    Garment,
    GarmentType,
    Listing,
    Occasion,
    Outfit,
    OutfitGarment,
    Season,
    Size,
    Style,
)
from app.schemas.closet import (
    CatalogItem,
    CatalogOut,
    GarmentCreate,
    GarmentOut,
    GarmentTypeOut,
    GarmentUpdate,
    SizeOut,
    SizeRef,
)
from app.services import garment_media, private_files
from app.services.auth import utcnow
from app.services.errors import ApiError


class ClosetError(ApiError):
    """Error del clóset y outfits; mismo comportamiento que ApiError."""


# Cargar los catálogos de cada prenda en pocas consultas, no una por prenda (problema "N+1").
_LOAD = (
    selectinload(Garment.garment_type).selectinload(GarmentType.category),
    selectinload(Garment.size),
    selectinload(Garment.seasons),
    selectinload(Garment.styles),
)


def _type_out(garment_type: GarmentType) -> GarmentTypeOut:
    return GarmentTypeOut(
        code=garment_type.code,
        name=garment_type.name,
        category=garment_type.category.code,
        slot=garment_type.slot,
        has_3d=garment_type.pipeline_code is not None,
    )


def to_out(garment: Garment) -> GarmentOut:
    return GarmentOut(
        uuid=garment.uuid,
        name=garment.name,
        garment_type=_type_out(garment.garment_type),
        fit=garment.fit,
        size=SizeRef(kind=garment.size.kind, code=garment.size.code) if garment.size else None,
        brand=garment.brand,
        primary_color_hex=garment.primary_color_hex,
        secondary_color_hex=garment.secondary_color_hex,
        is_favorite=garment.is_favorite,
        model_status=garment.model_status,
        seasons=sorted(season.code for season in garment.seasons),
        styles=sorted(style.code for style in garment.styles),
        **garment_media.urls(garment),
        created_at=garment.created_at,
        updated_at=garment.updated_at,
    )


def catalog(db: Session) -> CatalogOut:
    simple = lambda model: [CatalogItem(code=row.code, name=row.name) for row in db.scalars(select(model).order_by(model.id))]  # noqa: E731
    types = db.scalars(select(GarmentType).options(selectinload(GarmentType.category)).order_by(GarmentType.id))
    sizes = db.scalars(select(Size).order_by(Size.kind, Size.sort_order))
    return CatalogOut(
        categories=simple(Category),
        garment_types=[_type_out(t) for t in types],
        sizes=[SizeOut(kind=s.kind, code=s.code) for s in sizes],
        seasons=simple(Season),
        styles=simple(Style),
        occasions=simple(Occasion),
    )


# --- Traducir códigos del API a filas de catálogo -------------------------------------------------


def _garment_type(db: Session, code: str) -> GarmentType:
    row = db.scalar(select(GarmentType).where(GarmentType.code == code))
    if row is None:
        raise ClosetError(422, f"Unknown garment type '{code}'")
    return row


def _size(db: Session, ref: SizeRef, garment_type: GarmentType) -> Size:
    row = db.scalar(select(Size).where(Size.kind == ref.kind, Size.code == ref.code))
    if row is None:
        raise ClosetError(422, f"Unknown size '{ref.kind}/{ref.code}'")
    # Calzado con tallas de calzado, ropa con tallas de ropa; unitalla sirve para ambos.
    expected = "shoes" if garment_type.category.code == "shoes" else "clothing"
    if row.kind not in (expected, "one_size"):
        raise ClosetError(422, f"A {garment_type.code} uses {expected} sizes")
    return row


def _by_codes(db: Session, model, codes: list[str], label: str) -> list:
    unique = sorted(set(codes))
    rows = list(db.scalars(select(model).where(model.code.in_(unique))))
    missing = set(unique) - {row.code for row in rows}
    if missing:
        raise ClosetError(422, f"Unknown {label}: {', '.join(sorted(missing))}")
    return rows


def _check_colors(garment: Garment) -> None:
    if garment.secondary_color_hex and not garment.primary_color_hex:
        raise ClosetError(422, "A secondary color needs a primary color")


# --- Operaciones -----------------------------------------------------------------------------------


def list_garments(
    db: Session,
    person_id: int,
    category: str | None = None,
    garment_type: str | None = None,
    favorite: bool | None = None,
    season: str | None = None,
    style: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Garment]:
    query = (
        select(Garment)
        .join(Garment.garment_type)
        .join(GarmentType.category)
        .where(Garment.person_id == person_id, Garment.deleted_at.is_(None))
        .options(*_LOAD)
        .order_by(Garment.created_at.desc(), Garment.id.desc())
    )
    if category:
        query = query.where(Category.code == category)
    if garment_type:
        query = query.where(GarmentType.code == garment_type)
    if favorite is not None:
        query = query.where(Garment.is_favorite == favorite)
    if season:
        query = query.where(Garment.seasons.any(Season.code == season))
    if style:
        query = query.where(Garment.styles.any(Style.code == style))
    return list(db.scalars(query.limit(limit).offset(offset)))


def get_garment(db: Session, person_id: int, garment_uuid, deleted: bool = False) -> Garment:
    # Filtra también por dueño: una prenda ajena responde 404, igual que una que no existe.
    garment = db.scalar(
        select(Garment)
        .where(Garment.uuid == garment_uuid, Garment.person_id == person_id,
               Garment.deleted_at.is_not(None) if deleted else Garment.deleted_at.is_(None))
        .options(*_LOAD)
    )
    if garment is None:
        raise ClosetError(404, "Garment not found")
    return garment


def create_garment(db: Session, person_id: int, data: GarmentCreate) -> Garment:
    garment_type = _garment_type(db, data.garment_type)
    garment = Garment(
        person_id=person_id,
        name=data.name,
        garment_type=garment_type,
        fit=data.fit,
        size=_size(db, data.size, garment_type) if data.size else None,
        brand=data.brand or None,
        primary_color_hex=data.primary_color_hex,
        secondary_color_hex=data.secondary_color_hex,
        is_favorite=data.is_favorite,
        # Sin modelo 3D posible para este tipo: se marca desde ahora.
        model_status="processing" if garment_type.pipeline_code else "unsupported",
        seasons=_by_codes(db, Season, data.seasons, "season"),
        styles=_by_codes(db, Style, data.styles, "style"),
    )
    _check_colors(garment)
    db.add(garment)
    db.flush()
    return garment


def update_garment(db: Session, garment: Garment, data: GarmentUpdate) -> Garment:
    sent = data.model_fields_set  # solo lo que el cliente mandó de verdad
    for field in ("name", "fit", "is_favorite"):
        if field in sent:
            if getattr(data, field) is None:
                raise ClosetError(422, f"'{field}' cannot be null")
            setattr(garment, field, getattr(data, field))
    for field in ("brand", "primary_color_hex", "secondary_color_hex"):
        if field in sent:
            setattr(garment, field, getattr(data, field) or None)
    if "garment_type" in sent:
        if data.garment_type is None:
            raise ClosetError(422, "'garment_type' cannot be null")
        garment.garment_type = _garment_type(db, data.garment_type)
    if "size" in sent or "garment_type" in sent:
        # Al cambiar el tipo se revisa de nuevo la talla actual (una playera con talla de zapato no).
        ref = data.size if "size" in sent else (
            SizeRef(kind=garment.size.kind, code=garment.size.code) if garment.size else None
        )
        garment.size = _size(db, ref, garment.garment_type) if ref else None
    if "seasons" in sent:
        garment.seasons = _by_codes(db, Season, data.seasons or [], "season")
    if "styles" in sent:
        garment.styles = _by_codes(db, Style, data.styles or [], "style")
    _check_colors(garment)
    db.flush()
    return garment


def delete_garment(db: Session, garment: Garment) -> dict[str, int]:
    """Soft delete de la prenda y sus efectos, en la misma transacción (diccionario, secciones 6 y 7)."""
    now = utcnow()
    garment.deleted_at = now

    affected = list(
        db.scalars(
            select(Outfit)
            .join(OutfitGarment, OutfitGarment.outfit_id == Outfit.id)
            .where(OutfitGarment.garment_id == garment.id, Outfit.deleted_at.is_(None))
        )
    )
    outfits_deleted = 0
    for outfit in affected:
        # La captura mostraba esta prenda: quedó vieja. El frontend genera otra.
        private_files.remove(outfit.image_path)
        outfit.image_path = None
        remaining = db.scalar(
            select(func.count())
            .select_from(OutfitGarment)
            .join(Garment, Garment.id == OutfitGarment.garment_id)
            .where(OutfitGarment.outfit_id == outfit.id, Garment.deleted_at.is_(None))
        )
        if remaining == 0:
            outfit.deleted_at = now
            outfits_deleted += 1

    withdrawn = db.execute(
        update(Listing)
        .where(Listing.garment_id == garment.id, Listing.status.in_(("draft", "published")), Listing.deleted_at.is_(None))
        .values(status="withdrawn")
    ).rowcount
    db.flush()
    return {"outfits_updated": len(affected), "outfits_deleted": outfits_deleted, "listings_withdrawn": withdrawn}



def restore_garment(garment: Garment) -> None:
    """Deshacer el borrado. Los outfits que se borraron y las publicaciones retiradas no vuelven solos."""
    garment.deleted_at = None
