"""Contrato del clóset y los catálogos. Los catálogos se referencian por `code`, nunca por id."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

HEX_COLOR = re.compile(r"^#[0-9a-f]{6}$")
Fit = Literal["tight", "regular", "loose"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SizeRef(_Strict):
    kind: Literal["clothing", "shoes", "one_size"]
    code: str = Field(min_length=1, max_length=10)


def _hex(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.lower()
    if not HEX_COLOR.match(value):
        raise ValueError("Use a hex color like #a1b2c3")
    return value


class GarmentCreate(_Strict):
    name: str = Field(min_length=1, max_length=80)
    garment_type: str = Field(description="Código de garment_type, p. ej. 'tshirt'")
    fit: Fit = "regular"
    size: SizeRef | None = None
    brand: str | None = Field(default=None, max_length=80)
    primary_color_hex: str | None = None
    secondary_color_hex: str | None = None
    is_favorite: bool = False
    seasons: list[str] = Field(default_factory=list, max_length=4)
    styles: list[str] = Field(default_factory=list, max_length=10)

    _colors = field_validator("primary_color_hex", "secondary_color_hex")(classmethod(lambda cls, v: _hex(v)))


class GarmentUpdate(_Strict):
    """PATCH: solo cambian los campos que se mandan. Mandar null borra un campo opcional (brand, size, colores)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    garment_type: str | None = None
    fit: Fit | None = None
    size: SizeRef | None = None
    brand: str | None = Field(default=None, max_length=80)
    primary_color_hex: str | None = None
    secondary_color_hex: str | None = None
    is_favorite: bool | None = None
    seasons: list[str] | None = Field(default=None, max_length=4)
    styles: list[str] | None = Field(default=None, max_length=10)

    _colors = field_validator("primary_color_hex", "secondary_color_hex")(classmethod(lambda cls, v: _hex(v)))


class GarmentTypeOut(BaseModel):
    code: str
    name: str
    category: str
    slot: str
    has_3d: bool


class GarmentOut(BaseModel):
    uuid: UUID
    name: str
    garment_type: GarmentTypeOut
    fit: Fit
    size: SizeRef | None
    brand: str | None
    primary_color_hex: str | None
    secondary_color_hex: str | None
    is_favorite: bool
    model_status: Literal["processing", "ready", "failed", "unsupported"]
    seasons: list[str]
    styles: list[str]
    # Recortes sin fondo y modelo 3D (solo para el dueño); None mientras no existan.
    front_url: str | None = None
    back_url: str | None = None
    model_url: str | None = None
    created_at: datetime
    updated_at: datetime


class CatalogItem(BaseModel):
    code: str
    name: str


class SizeOut(BaseModel):
    kind: str
    code: str


class CatalogOut(BaseModel):
    categories: list[CatalogItem]
    garment_types: list[GarmentTypeOut]
    sizes: list[SizeOut]
    seasons: list[CatalogItem]
    styles: list[CatalogItem]
    occasions: list[CatalogItem]
