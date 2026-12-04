"""Perfil propio (editar) y perfiles públicos de personas y tiendas."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import _Strict, check_hex, check_username

Relation = Literal["self", "friends", "request_sent", "request_received", "none"]


class ProfileUpdate(_Strict):
    """Solo se cambian los campos enviados. `username`, `birth_date` y `height_cm` son de personas; `description`, de tiendas."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    username: str | None = None
    birth_date: date | None = None
    height_cm: Decimal | None = Field(default=None, ge=100, le=250, decimal_places=1)
    description: str | None = Field(default=None, max_length=500)
    # Un color de banner quita la imagen de banner (la base no permite ambos).
    banner_color_hex: str | None = None

    _username = field_validator("username")(lambda cls, v: check_username(v) if v is not None else None)
    _hex = field_validator("banner_color_hex")(lambda cls, v: check_hex(v))


class _Images(BaseModel):
    photo_url: str | None
    banner_url: str | None
    banner_color_hex: str | None


class PersonCard(BaseModel):
    """Lo mínimo para mostrar a alguien en una lista (amigos, invitados, vendedores)."""

    username: str
    name: str
    photo_url: str | None


class PersonProfile(_Images):
    """Perfil propio: incluye fecha de nacimiento y estatura, que nadie más ve."""

    uuid: UUID
    username: str
    name: str
    birth_date: date
    height_cm: Decimal


class StoreProfile(_Images):
    uuid: UUID
    name: str
    description: str | None


class PersonPublic(_Images):
    username: str
    name: str
    relation: Relation


class StorePublic(StoreProfile):
    is_favorite: bool | None  # None sin sesión o con cuenta de tienda
