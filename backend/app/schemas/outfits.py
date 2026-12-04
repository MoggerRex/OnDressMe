"""Contrato de outfits. Las prendas se referencian por su uuid; la ocasión por su code."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.closet import GarmentOut


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OutfitItemIn(_Strict):
    garment: UUID
    # 0 = capa de abajo (playera); mayor = encima (chamarra). TINYINT UNSIGNED en la base.
    layer: int = Field(default=0, ge=0, le=255)


class OutfitCreate(_Strict):
    name: str = Field(min_length=1, max_length=80)
    occasion: str | None = None
    items: list[OutfitItemIn] = Field(min_length=1, max_length=20)


class OutfitUpdate(_Strict):
    """PATCH: solo lo enviado. `items` reemplaza la lista completa (y borra la captura, que queda vieja)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    occasion: str | None = None
    items: list[OutfitItemIn] | None = Field(default=None, min_length=1, max_length=20)


class OutfitItemOut(BaseModel):
    layer: int
    garment: GarmentOut


class OutfitOut(BaseModel):
    uuid: UUID
    name: str
    occasion: str | None
    has_image: bool
    # Solo prendas activas: las borradas no se muestran (diccionario, sección 6).
    items: list[OutfitItemOut]
    created_at: datetime
    updated_at: datetime


class OutfitSuggestionRequest(_Strict):
    """Cuerpo de POST /api/outfits/jobs: prendas a combinar (vacío = todo el clóset) y preferencias libres."""

    garments: list[UUID] = Field(default_factory=list, max_length=200)
    preferences: dict[str, Any] = Field(default_factory=dict)
