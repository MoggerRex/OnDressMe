"""`garment`: cada prenda del clóset, y sus temporadas y estilos. Ver docs/diccionario-datos.md, sección 5."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import CHAR, JSON, Boolean, CheckConstraint, Column, ForeignKey, String, Table, false, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import CATALOG_ID, ID, Base, PublicUuid, SoftDelete, Timestamps

if TYPE_CHECKING:
    from app.database.models.garment_catalog import GarmentType, Season, Size, Style

FITS = ("tight", "regular", "loose")  # los del pipeline 3D
MODEL_STATUSES = ("processing", "ready", "failed", "unsupported")
HEX = "REGEXP '^#[0-9a-fA-F]{6}$'"

# Tablas puente N:M. Solo tienen las dos llaves (PK compuesta), así que no necesitan clase propia.
# ondelete="CASCADE" en garment_id: si la prenda se borra de verdad, sus filas puente sobran.
# Es la excepción a RESTRICT porque estas filas no tienen archivos que puedan quedar huérfanos.
garment_season = Table(
    "garment_season",
    Base.metadata,
    Column("garment_id", ID, ForeignKey("garment.id", ondelete="CASCADE"), primary_key=True),
    Column("season_id", CATALOG_ID, ForeignKey("season.id"), primary_key=True),
)
garment_style = Table(
    "garment_style",
    Base.metadata,
    Column("garment_id", ID, ForeignKey("garment.id", ondelete="CASCADE"), primary_key=True),
    Column("style_id", CATALOG_ID, ForeignKey("style.id"), primary_key=True),
)


class Garment(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "garment"
    __table_args__ = (
        CheckConstraint(f"fit IN {FITS}", name="fit"),
        CheckConstraint(f"model_status IN {MODEL_STATUSES}", name="model_status"),
        CheckConstraint("model_status <> 'ready' OR model_path IS NOT NULL", name="ready_has_model"),
        CheckConstraint(f"primary_color_hex {HEX}", name="primary_color_hex"),
        CheckConstraint(f"secondary_color_hex {HEX}", name="secondary_color_hex"),
        # No hay color secundario sin principal.
        CheckConstraint("secondary_color_hex IS NULL OR primary_color_hex IS NOT NULL", name="secondary_needs_primary"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id"))
    name: Mapped[str] = mapped_column(String(80))
    # La categoría sale del tipo: guardarla también sería redundante.
    garment_type_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("garment_type.id"))
    fit: Mapped[str] = mapped_column(String(8), server_default=text("'regular'"))
    size_id: Mapped[int | None] = mapped_column(CATALOG_ID, ForeignKey("size.id"))
    brand: Mapped[str | None] = mapped_column(String(80))
    primary_color_hex: Mapped[str | None] = mapped_column(CHAR(7))
    secondary_color_hex: Mapped[str | None] = mapped_column(CHAR(7))
    is_favorite: Mapped[bool] = mapped_column(Boolean, server_default=false())
    model_status: Mapped[str] = mapped_column(String(12), server_default=text("'processing'"))
    # Recortes privados sin fondo: miniatura del clóset y entrada para retexturizar.
    front_crop_path: Mapped[str | None] = mapped_column(String(255))
    back_crop_path: Mapped[str | None] = mapped_column(String(255))
    mesh_path: Mapped[str | None] = mapped_column(String(255))
    model_path: Mapped[str | None] = mapped_column(String(255))
    # Cuerpo al que se ajustó. Si difiere de avatar.body_fingerprint, hay que reajustar.
    body_fingerprint: Mapped[str | None] = mapped_column(CHAR(64))
    # Métricas y advertencias del pipeline. La base nunca filtra por aquí.
    pipeline_info: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    garment_type: Mapped["GarmentType"] = relationship()
    size: Mapped["Size | None"] = relationship()
    # secondary=: SQLAlchemy lee y escribe la tabla puente por ti (garment.seasons.append(...)).
    seasons: Mapped[list["Season"]] = relationship(secondary=garment_season)
    styles: Mapped[list["Style"]] = relationship(secondary=garment_style)
