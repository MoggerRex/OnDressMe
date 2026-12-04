"""Marketplace: feed público, publicaciones propias, fotos y favoritos. Ver docs/api.md."""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse

from app.api import files
from app.api.auth import DbSession, Limit, Offset, current_account, current_person, optional_account
from app.database.models import Account, Person
from app.schemas.marketplace import Condition, ListingCreate, ListingOut, ListingUpdate, Status
from app.schemas.profile import StorePublic
from app.services import marketplace, profile

router = APIRouter(prefix="/api", tags=["marketplace"])
CurrentAccount = Annotated[Account, Depends(current_account)]
Viewer = Annotated[Account | None, Depends(optional_account)]
Me = Annotated[Person, Depends(current_person)]


def _many(db, listings, viewer: Account | None) -> list[ListingOut]:
    favorites = None
    if viewer is not None and viewer.person is not None:
        favorites = marketplace.favorite_ids(db, viewer.person.id, [x.id for x in listings])
    return [marketplace.to_out(db, x, viewer, favorites) for x in listings]


def _one(db, listing_uuid, viewer: Account) -> ListingOut:
    db.expire_all()
    return marketplace.to_out(db, marketplace.get_listing(db, listing_uuid, viewer), viewer)


@router.get("/listings")
def feed(
    db: DbSession, viewer: Viewer, q: str | None = None, category: str | None = None, garment_type: str | None = None,
    size: str | None = None, condition: Condition | None = None, min_price: Decimal | None = None,
    max_price: Decimal | None = None, store: UUID | None = None, seller: str | None = None,
    limit: Limit = 30, offset: Offset = 0,
) -> list[ListingOut]:
    """Público: publicaciones activas, las más nuevas primero."""
    filters = {"q": q, "category": category, "garment_type": garment_type, "size": size, "condition": condition,
               "min_price": min_price, "max_price": max_price, "store": store, "seller": seller}
    return _many(db, marketplace.feed(db, filters, limit, offset), viewer)


@router.get("/listings/mine")
def my_listings(
    account: CurrentAccount, db: DbSession, status: Status | None = None, limit: Limit = 50, offset: Offset = 0
) -> list[ListingOut]:
    return _many(db, marketplace.mine(db, account, status, limit, offset), account)


@router.post("/listings", status_code=status.HTTP_201_CREATED)
def create_listing(data: ListingCreate, account: CurrentAccount, db: DbSession) -> ListingOut:
    """Se crea como borrador: sube fotos y luego cambia `status` a `published`."""
    listing = marketplace.create_listing(db, account, data)
    db.commit()
    return _one(db, listing.uuid, account)


@router.get("/listings/{listing_uuid}")
def get_listing(listing_uuid: UUID, db: DbSession, viewer: Viewer) -> ListingOut:
    return marketplace.to_out(db, marketplace.get_listing(db, listing_uuid, viewer), viewer)


@router.patch("/listings/{listing_uuid}")
def update_listing(listing_uuid: UUID, data: ListingUpdate, account: CurrentAccount, db: DbSession) -> ListingOut:
    listing = marketplace.get_listing(db, listing_uuid, account, owner_only=True)
    marketplace.update_listing(db, account, listing, data.model_dump(exclude_unset=True))
    db.commit()
    return _one(db, listing_uuid, account)


@router.delete("/listings/{listing_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(listing_uuid: UUID, account: CurrentAccount, db: DbSession) -> None:
    marketplace.delete_listing(db, marketplace.get_listing(db, listing_uuid, account, owner_only=True))
    db.commit()


@router.post("/listings/{listing_uuid}/photos", status_code=status.HTTP_201_CREATED)
async def add_photo(
    listing_uuid: UUID, account: CurrentAccount, db: DbSession, image: Annotated[UploadFile, File()]
) -> ListingOut:
    """Hasta 8 fotos. Se guardan como WebP sin metadatos (sin ubicación)."""
    listing = marketplace.get_listing(db, listing_uuid, account, owner_only=True)
    marketplace.add_photo(db, listing, await files.read_upload(image))
    db.commit()
    return _one(db, listing_uuid, account)


@router.delete("/listings/{listing_uuid}/photos/{number}", status_code=status.HTTP_204_NO_CONTENT)
def remove_photo(listing_uuid: UUID, number: int, account: CurrentAccount, db: DbSession) -> None:
    marketplace.remove_photo(db, marketplace.get_listing(db, listing_uuid, account, owner_only=True), number)
    db.commit()


@router.get("/listings/{listing_uuid}/photos/{number}", response_class=FileResponse)
def get_photo(listing_uuid: UUID, number: int, db: DbSession, viewer: Viewer) -> FileResponse:
    listing = marketplace.get_listing(db, listing_uuid, viewer)
    public = listing.status in marketplace.PUBLIC_STATUSES
    return files.send(marketplace.photo_path(listing, number), cache=files.PUBLIC if public else files.PRIVATE)


# --- Favoritos (cuentas personales) -----------------------------------------------------------------


@router.get("/favorites/listings")
def favorite_listings(me: Me, account: CurrentAccount, db: DbSession, limit: Limit = 50, offset: Offset = 0) -> list[ListingOut]:
    return _many(db, marketplace.favorite_listings(db, me.id, limit, offset), account)


@router.put("/favorites/listings/{listing_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def add_favorite_listing(listing_uuid: UUID, me: Me, account: CurrentAccount, db: DbSession) -> None:
    marketplace.set_favorite_listing(db, me.id, marketplace.get_listing(db, listing_uuid, account), True)
    db.commit()


@router.delete("/favorites/listings/{listing_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite_listing(listing_uuid: UUID, me: Me, account: CurrentAccount, db: DbSession) -> None:
    marketplace.set_favorite_listing(db, me.id, marketplace.get_listing(db, listing_uuid, account), False)
    db.commit()


@router.get("/favorites/stores")
def favorite_stores(me: Me, db: DbSession) -> list[StorePublic]:
    return [StorePublic(**profile.store_profile(s).model_dump(), is_favorite=True) for s in marketplace.favorite_stores(db, me.id)]


@router.put("/favorites/stores/{store_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def add_favorite_store(store_uuid: UUID, me: Me, db: DbSession) -> None:
    marketplace.set_favorite_store(db, me.id, profile.find_store(db, store_uuid), True)
    db.commit()


@router.delete("/favorites/stores/{store_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite_store(store_uuid: UUID, me: Me, db: DbSession) -> None:
    marketplace.set_favorite_store(db, me.id, profile.find_store(db, store_uuid), False)
    db.commit()
