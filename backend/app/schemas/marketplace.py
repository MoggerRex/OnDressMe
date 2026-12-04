"""Publicaciones del marketplace y favoritos."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.auth import _Strict
from app.schemas.closet import GarmentTypeOut, SizeRef

Condition = Literal["new_with_tags", "like_new", "very_good", "good", "fair"]
Status = Literal["draft", "published", "sold", "withdrawn"]
PRICE = {"gt": 0, "le": Decimal("99999999.99"), "decimal_places": 2}


class ListingCreate(_Strict):
    """Con `garment` (una prenda de tu clóset) se copian título, tipo, talla y marca si no los envías."""

    garment: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=1000)
    garment_type: str | None = None
    size: SizeRef | None = None
    brand: str | None = Field(default=None, max_length=80)
    item_condition: Condition
    price: Decimal = Field(**PRICE)
    shows_phone: bool = False
    shows_email: bool = True
    status: Literal["draft", "published"] = "draft"


class ListingUpdate(_Strict):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, min_length=1, max_length=1000)
    garment_type: str | None = None
    size: SizeRef | None = None
    brand: str | None = Field(default=None, max_length=80)
    item_condition: Condition | None = None
    price: Decimal | None = Field(default=None, **PRICE)
    shows_phone: bool | None = None
    shows_email: bool | None = None
    status: Status | None = None


class SellerOut(BaseModel):
    type: Literal["personal", "store"]
    name: str
    username: str | None  # personas
    store_uuid: UUID | None  # tiendas
    photo_url: str | None


class ContactOut(BaseModel):
    email: str | None
    phone: str | None


class ListingOut(BaseModel):
    uuid: UUID
    title: str
    description: str
    garment_type: GarmentTypeOut
    size: SizeRef
    brand: str | None
    item_condition: Condition
    price: Decimal
    currency: str
    status: Status
    shows_phone: bool
    shows_email: bool
    photos: list[str]
    seller: SellerOut
    is_mine: bool
    is_favorite: bool | None  # None sin sesión o con cuenta de tienda
    contact: ContactOut | None  # solo con sesión y si está publicada
    garment: UUID | None  # solo para quien vende
    created_at: datetime
    updated_at: datetime
