"""`avatar`: el cuerpo 3D de una persona. Ver docs/diccionario-datos.md, sección 4.

La foto de cuerpo no se guarda: solo el resultado (GLB) y la base para volver a esculpir.
"""

from decimal import Decimal

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, Base, PublicUuid, Timestamps

STATUSES = ("processing", "ready", "failed")
SHAPE_SOURCES = ("photo", "manual", "no_segmentation", "error")

# Rangos de los controles de body_shape.py: (mínimo, máximo). El neutro es 1.00.
FACTOR_RANGES = {
    "chest_factor": (0.85, 1.40),
    "waist_factor": (0.80, 1.35),
    "hips_factor": (0.85, 1.40),
    "arms_factor": (0.80, 1.70),
    "legs_factor": (0.80, 1.50),
}


def _factor() -> Mapped[Decimal]:
    # server_default: si el backend no manda el valor, MySQL pone 1.00 (cuerpo sin cambios).
    return mapped_column(Numeric(3, 2), server_default=text("1.00"))


class Avatar(PublicUuid, Timestamps, Base):
    __tablename__ = "avatar"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUSES}", name="status"),
        CheckConstraint(f"shape_source IN {SHAPE_SOURCES}", name="shape_source"),
        # Un avatar listo siempre tiene su archivo.
        CheckConstraint("status <> 'ready' OR model_path IS NOT NULL", name="ready_has_model"),
        CheckConstraint("bust_cm BETWEEN 0 AND 11", name="bust_cm"),
        *(CheckConstraint(f"{column} BETWEEN {low} AND {high}", name=column) for column, (low, high) in FACTOR_RANGES.items()),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # unique: una persona, un avatar. Regenerar actualiza esta misma fila.
    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id"), unique=True)
    model_path: Mapped[str | None] = mapped_column(String(255))
    base_path: Mapped[str | None] = mapped_column(String(255))
    # SHA-256 en hexadecimal (64 caracteres) del cuerpo; las prendas guardan el mismo valor.
    body_fingerprint: Mapped[str | None] = mapped_column(CHAR(64))
    status: Mapped[str] = mapped_column(String(12), server_default=text("'processing'"))
    shape_source: Mapped[str | None] = mapped_column(String(20))
    chest_factor: Mapped[Decimal] = _factor()
    waist_factor: Mapped[Decimal] = _factor()
    hips_factor: Mapped[Decimal] = _factor()
    arms_factor: Mapped[Decimal] = _factor()
    legs_factor: Mapped[Decimal] = _factor()
    bust_cm: Mapped[Decimal] = mapped_column(Numeric(4, 2), server_default=text("0.00"))
