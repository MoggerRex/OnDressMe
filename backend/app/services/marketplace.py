"""Marketplace: publicaciones de personas y tiendas, sus fotos y los favoritos.

Estados: draft → published → sold (final) | withdrawn → published.
Publicar exige al menos una foto y, si se muestra el teléfono, que la cuenta tenga uno.
Las publicaciones `published` y `sold` las ve cualquiera; `draft` y `withdrawn`, solo quien vende.
El contacto (correo/teléfono) solo se muestra con sesión iniciada, para dificultar que lo recolecten bots.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    Account,
    Category,
    FavoriteListing,
    FavoriteStore,
    Garment,
    GarmentType,
    Listing,
    ListingPhoto,
    Person,
    Size,
    Store,
)
from app.schemas.closet import SizeRef
from app.schemas.marketplace import ContactOut, ListingCreate, ListingOut, SellerOut
from app.services import closet, private_files, profile
from app.services.auth import utcnow
from app.services.errors import ApiError

MAX_PHOTOS = 8
PUBLIC_STATUSES = ("published", "sold")
TRANSITIONS = {
    "draft": {"published"},
    "published": {"sold", "withdrawn"},
    "withdrawn": {"published"},
    "sold": set(),
}

_LOAD = (
    selectinload(Listing.garment_type).selectinload(GarmentType.category),
    selectinload(Listing.size),
    selectinload(Listing.photos),
    selectinload(Listing.account).selectinload(Account.person),
    selectinload(Listing.account).selectinload(Account.store),
)


def _seller(account: Account) -> SellerOut:
    if account.person is not None:
        person = account.person
        return SellerOut(type="personal", name=person.name, username=person.username, store_uuid=None,
                         photo_url=profile.person_image_url(person, "photo"))
    store = account.store
    return SellerOut(type="store", name=store.name, username=None, store_uuid=store.uuid,
                     photo_url=profile.store_image_url(store, "photo"))


def to_out(db: Session, listing: Listing, viewer: Account | None, favorites: set[int] | None = None) -> ListingOut:
    mine = viewer is not None and viewer.id == listing.account_id
    is_favorite = None
    if viewer is not None and viewer.person is not None:
        if favorites is None:
            favorites = favorite_ids(db, viewer.person.id, [listing.id])
        is_favorite = listing.id in favorites
    contact = None
    if viewer is not None and (listing.status == "published" or mine):
        contact = ContactOut(email=listing.account.email if listing.shows_email else None,
                             phone=listing.account.phone if listing.shows_phone else None)
    garment_uuid = None
    if mine and listing.garment_id:
        garment_uuid = db.scalar(select(Garment.uuid).where(Garment.id == listing.garment_id))
    return ListingOut(
        uuid=listing.uuid, title=listing.title, description=listing.description,
        garment_type=closet._type_out(listing.garment_type),
        size=SizeRef(kind=listing.size.kind, code=listing.size.code), brand=listing.brand,
        item_condition=listing.item_condition, price=listing.price, currency=listing.currency, status=listing.status,
        shows_phone=listing.shows_phone, shows_email=listing.shows_email,
        photos=[f"/api/listings/{listing.uuid}/photos/{p.sort_order}?v={int(p.created_at.timestamp())}" for p in listing.photos],
        seller=_seller(listing.account), is_mine=mine, is_favorite=is_favorite, contact=contact,
        garment=garment_uuid, created_at=listing.created_at, updated_at=listing.updated_at,
    )


def favorite_ids(db: Session, person_id: int, listing_ids: list[int]) -> set[int]:
    return set(db.scalars(select(FavoriteListing.listing_id).where(
        FavoriteListing.person_id == person_id, FavoriteListing.listing_id.in_(listing_ids))))


def _visible(statement):
    """Publicaciones que cualquiera puede ver: públicas, no borradas, de cuentas activas."""
    return statement.join(Listing.account).where(
        Listing.status.in_(PUBLIC_STATUSES), Listing.deleted_at.is_(None), Account.deleted_at.is_(None))


def feed(db: Session, filters: dict, limit: int, offset: int) -> list[Listing]:
    statement = select(Listing).options(*_LOAD).join(Listing.account).where(
        Listing.status == "published", Listing.deleted_at.is_(None), Account.deleted_at.is_(None))
    if filters.get("q"):
        words = filters["q"].replace("%", "").replace("_", "")
        statement = statement.where(Listing.title.like(f"%{words}%"))
    if filters.get("garment_type"):
        statement = statement.where(Listing.garment_type.has(GarmentType.code == filters["garment_type"]))
    if filters.get("category"):
        statement = statement.where(Listing.garment_type.has(GarmentType.category.has(Category.code == filters["category"])))
    if filters.get("size"):
        statement = statement.where(Listing.size.has(Size.code == filters["size"]))
    if filters.get("condition"):
        statement = statement.where(Listing.item_condition == filters["condition"])
    if filters.get("min_price") is not None:
        statement = statement.where(Listing.price >= filters["min_price"])
    if filters.get("max_price") is not None:
        statement = statement.where(Listing.price <= filters["max_price"])
    if filters.get("store"):
        statement = statement.where(Account.store.has(Store.uuid == filters["store"]))
    if filters.get("seller"):
        statement = statement.where(Account.person.has(Person.username == filters["seller"].lower()))
    return list(db.scalars(statement.order_by(Listing.created_at.desc(), Listing.id.desc()).limit(limit).offset(offset)))


def mine(db: Session, account: Account, status: str | None, limit: int, offset: int) -> list[Listing]:
    statement = select(Listing).options(*_LOAD).where(Listing.account_id == account.id, Listing.deleted_at.is_(None))
    if status:
        statement = statement.where(Listing.status == status)
    return list(db.scalars(statement.order_by(Listing.created_at.desc()).limit(limit).offset(offset)))


def get_listing(db: Session, listing_uuid, viewer: Account | None, owner_only: bool = False) -> Listing:
    listing = db.scalar(select(Listing).options(*_LOAD).join(Listing.account).where(
        Listing.uuid == listing_uuid, Listing.deleted_at.is_(None), Account.deleted_at.is_(None)))
    mine = listing is not None and viewer is not None and viewer.id == listing.account_id
    if listing is None or (not mine and (owner_only or listing.status not in PUBLIC_STATUSES)):
        raise ApiError(404, "Listing not found")
    return listing


def _check_publishable(listing: Listing, account: Account) -> None:
    if not listing.photos:
        raise ApiError(422, "Add at least one photo before publishing")
    if listing.shows_phone and not account.phone:
        raise ApiError(422, "Add a phone to your account to show it")


def _check_contact(listing: Listing) -> None:
    if not (listing.shows_phone or listing.shows_email):
        raise ApiError(422, "Show at least one way to contact you")


def create_listing(db: Session, account: Account, data: ListingCreate) -> Listing:
    garment = None
    if data.garment is not None:
        if account.person is None:
            raise ApiError(422, "Stores do not have a closet")
        garment = closet.get_garment(db, account.person.id, data.garment)  # 404 si no es suya
    garment_type_code = data.garment_type or (garment.garment_type.code if garment else None)
    if garment_type_code is None or (data.title or (garment.name if garment else None)) is None:
        raise ApiError(422, "title and garment_type are required without a garment")
    garment_type = closet._garment_type(db, garment_type_code)
    size_ref = data.size or (SizeRef(kind=garment.size.kind, code=garment.size.code) if garment and garment.size else None)
    if size_ref is None:
        raise ApiError(422, "size is required")
    listing = Listing(
        account_id=account.id, garment_id=garment.id if garment else None,
        title=data.title or garment.name, description=data.description, garment_type=garment_type,
        size=closet._size(db, size_ref, garment_type), brand=data.brand if data.brand is not None else (garment.brand if garment else None),
        item_condition=data.item_condition, price=data.price, shows_phone=data.shows_phone, shows_email=data.shows_email,
        status="draft",
    )
    _check_contact(listing)
    db.add(listing)
    db.flush()
    if data.status == "published":
        _check_publishable(listing, account)  # una publicación nueva aún no tiene fotos: 422
    return listing


def update_listing(db: Session, account: Account, listing: Listing, changes: dict) -> None:
    if listing.status == "sold":
        raise ApiError(422, "A sold listing cannot be changed")
    for field in ("title", "description", "item_condition", "price", "shows_phone", "shows_email"):
        if field in changes:
            if changes[field] is None:
                raise ApiError(422, f"{field} cannot be empty")
            setattr(listing, field, changes[field])
    if "brand" in changes:
        listing.brand = changes["brand"]
    if changes.get("garment_type"):
        listing.garment_type = closet._garment_type(db, changes["garment_type"])
    if changes.get("size") or changes.get("garment_type"):
        ref = SizeRef(**changes["size"]) if changes.get("size") else SizeRef(kind=listing.size.kind, code=listing.size.code)
        listing.size = closet._size(db, ref, listing.garment_type)
    _check_contact(listing)
    new_status = changes.get("status")
    if new_status and new_status != listing.status:
        if new_status not in TRANSITIONS[listing.status]:
            raise ApiError(422, f"A {listing.status} listing cannot become {new_status}")
        listing.status = new_status
    if listing.status == "published":
        _check_publishable(listing, account)


def delete_listing(db: Session, listing: Listing) -> None:
    """Soft delete; las fotos sí se borran (ya nadie las puede ver)."""
    for photo in list(listing.photos):
        private_files.remove(photo.photo_path)
        db.delete(photo)
    listing.deleted_at = utcnow()


def add_photo(db: Session, listing: Listing, data: bytes) -> None:
    if listing.status == "sold":
        raise ApiError(422, "A sold listing cannot be changed")
    if len(listing.photos) >= MAX_PHOTOS:
        raise ApiError(422, f"At most {MAX_PHOTOS} photos")
    order = max((p.sort_order for p in listing.photos), default=-1) + 1
    path = private_files.store_image(f"listings/{listing.uuid}/{order}", data, max_side=1600)
    listing.photos.append(ListingPhoto(photo_path=path, sort_order=order))
    db.flush()


def remove_photo(db: Session, listing: Listing, sort_order: int) -> None:
    photo = next((p for p in listing.photos if p.sort_order == sort_order), None)
    if photo is None:
        raise ApiError(404, "Photo not found")
    if listing.status == "published" and len(listing.photos) == 1:
        raise ApiError(422, "A published listing needs at least one photo")
    private_files.remove(photo.photo_path)
    listing.photos.remove(photo)
    db.delete(photo)


def photo_path(listing: Listing, sort_order: int) -> str | None:
    return next((p.photo_path for p in listing.photos if p.sort_order == sort_order), None)


# --- Favoritos ---------------------------------------------------------------------------------------


def set_favorite_listing(db: Session, person_id: int, listing: Listing, on: bool) -> None:
    current = db.get(FavoriteListing, (person_id, listing.id))
    if on and current is None:
        if listing.account.person is not None and listing.account.person.id == person_id:
            raise ApiError(422, "You cannot favorite your own listing")
        db.add(FavoriteListing(person_id=person_id, listing_id=listing.id))
    elif not on and current is not None:
        db.delete(current)


def favorite_listings(db: Session, person_id: int, limit: int, offset: int) -> list[Listing]:
    statement = _visible(select(Listing).options(*_LOAD).join(
        FavoriteListing, FavoriteListing.listing_id == Listing.id).where(FavoriteListing.person_id == person_id))
    return list(db.scalars(statement.order_by(FavoriteListing.created_at.desc()).limit(limit).offset(offset)))


def set_favorite_store(db: Session, person_id: int, store: Store, on: bool) -> None:
    current = db.get(FavoriteStore, (person_id, store.id))
    if on and current is None:
        db.add(FavoriteStore(person_id=person_id, store_id=store.id))
    elif not on and current is not None:
        db.delete(current)


def favorite_stores(db: Session, person_id: int) -> list[Store]:
    return list(db.scalars(
        select(Store).join(FavoriteStore, FavoriteStore.store_id == Store.id).join(Account)
        .where(FavoriteStore.person_id == person_id, Account.deleted_at.is_(None))
        .order_by(FavoriteStore.created_at.desc())
    ))

