"""Avatar 3D de la persona."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.auth import _Strict


class AvatarOut(BaseModel):
    uuid: UUID
    status: Literal["processing", "ready", "failed"]
    shape_source: str | None
    model_url: str | None
    chest_factor: Decimal
    waist_factor: Decimal
    hips_factor: Decimal
    arms_factor: Decimal
    legs_factor: Decimal
    bust_cm: Decimal
    updated_at: datetime


class AvatarAdjust(_Strict):
    """Ajustes manuales del cuerpo (1.00 = sin cambio). Mismos rangos que la base."""

    chest_factor: Decimal | None = Field(default=None, ge=Decimal("0.85"), le=Decimal("1.40"), decimal_places=2)
    waist_factor: Decimal | None = Field(default=None, ge=Decimal("0.80"), le=Decimal("1.35"), decimal_places=2)
    hips_factor: Decimal | None = Field(default=None, ge=Decimal("0.85"), le=Decimal("1.40"), decimal_places=2)
    arms_factor: Decimal | None = Field(default=None, ge=Decimal("0.80"), le=Decimal("1.70"), decimal_places=2)
    legs_factor: Decimal | None = Field(default=None, ge=Decimal("0.80"), le=Decimal("1.50"), decimal_places=2)
    bust_cm: Decimal | None = Field(default=None, ge=0, le=11, decimal_places=2)


class JobStarted(BaseModel):
    job_id: str | None  # None cuando no hace falta procesar (p. ej. prendas sin 3D)
    status: str
