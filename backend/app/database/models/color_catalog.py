"""Catálogos de colorimetría: las 4 estaciones y sus 12 variantes. Ver docs/diccionario-datos.md, sección 4.

Los datos iniciales se insertan en la migración. Los `code` deben coincidir con las llaves de
app/services/colorimetry/variants.py; la paleta de cada variante vive ahí, no en la base.
"""

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import CATALOG_ID, Base


class ColorSeason(Base):
    __tablename__ = "color_season"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(20))


class ColorVariant(Base):
    __tablename__ = "color_variant"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    color_season_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("color_season.id"))
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(30))
