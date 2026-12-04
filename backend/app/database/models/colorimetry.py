"""`colorimetry`: el resultado del análisis de color de una persona. Ver docs/diccionario-datos.md, sección 4.

Solo el resultado: ni la foto, ni las respuestas del cuestionario, ni los colores detectados de
piel, cabello y ojos (el tono de piel puede revelar origen étnico, dato sensible).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import CATALOG_ID, ID, UTC_DATETIME, Base, Timestamps

ALLOWED = {
    "undertone": ("warm", "cool", "neutral"),
    "undertone_lean": ("warm", "cool"),
    "undertone_strength": ("clear", "leaning", "balanced"),
    "depth": ("light", "deep"),
    "contrast": ("high", "medium", "soft"),
    "confidence_label": ("low", "medium", "high"),
}
SCORES = ("undertone_score", "depth_score", "chroma_score")


class Colorimetry(Timestamps, Base):
    __tablename__ = "colorimetry"
    __table_args__ = (
        *(CheckConstraint(f"{column} IN {values}", name=column) for column, values in ALLOWED.items()),
        *(CheckConstraint(f"{column} BETWEEN -1 AND 1", name=column) for column in SCORES),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence"),
        # "neutral" solo cuando la fuerza no es "clear", y al revés (así lo calcula rules.py).
        CheckConstraint("(undertone = 'neutral') = (undertone_strength <> 'clear')", name="neutral_strength"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # unique: un resultado por persona. "Repetir análisis" reemplaza la fila.
    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id"), unique=True)
    # La estación sale de la variante: guardarla aquí también sería redundante.
    color_variant_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("color_variant.id"))
    undertone: Mapped[str] = mapped_column(String(10))
    undertone_lean: Mapped[str] = mapped_column(String(4))
    undertone_strength: Mapped[str] = mapped_column(String(10))
    depth: Mapped[str] = mapped_column(String(5))
    contrast: Mapped[str] = mapped_column(String(6))
    undertone_score: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    depth_score: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    chroma_score: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    confidence: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    confidence_label: Mapped[str] = mapped_column(String(6))
    rules_version: Mapped[str] = mapped_column(String(20))
    analyzed_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
