"""Catálogos de prendas y outfits. Ver docs/diccionario-datos.md, sección 5.

Los administra el equipo: agregar un valor es una migración nueva con op.bulk_insert, no un cambio de código.
Los datos iniciales están en la migración que crea estas tablas.
"""

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.mysql import SMALLINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import CATALOG_ID, Base

SLOTS = ("torso", "legs", "feet", "head", "accessory")
SIZE_KINDS = ("clothing", "shoes", "one_size")


class Category(Base):
    __tablename__ = "category"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))


class GarmentType(Base):
    __tablename__ = "garment_type"
    __table_args__ = (CheckConstraint(f"slot IN {SLOTS}", name="slot"),)

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    category_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("category.id"))
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))
    # Zona del maniquí donde se pone.
    slot: Mapped[str] = mapped_column(String(10))
    # Valor que entiende el pipeline 3D (backend-sam3d). NULL = sin modelo 3D por ahora.
    pipeline_code: Mapped[str | None] = mapped_column(String(20))

    category: Mapped["Category"] = relationship()


class Size(Base):
    __tablename__ = "size"
    __table_args__ = (
        # "kind" y no "system": SYSTEM es palabra reservada de MySQL 8.
        CheckConstraint(f"kind IN {SIZE_KINDS}", name="kind"),
        # "M" de ropa y "M" de otro sistema pueden convivir; dentro de un sistema, no se repite.
        UniqueConstraint("kind", "code"),
    )

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    code: Mapped[str] = mapped_column(String(10))
    # Orden para mostrar: XS antes que S aunque alfabéticamente no lo sea.
    sort_order: Mapped[int] = mapped_column(SMALLINT(unsigned=True))


class Season(Base):
    """Cuándo se usa una prenda. No confundir con color_season (colorimetría)."""

    __tablename__ = "season"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(20))


class Style(Base):
    __tablename__ = "style"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))


class Occasion(Base):
    __tablename__ = "occasion"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))
