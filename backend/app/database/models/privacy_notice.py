"""`privacy_notice`: versiones publicadas del aviso de privacidad. Ver docs/diccionario-datos.md, sección 3.

Habrá pocas versiones, así que usa CATALOG_ID (SMALLINT) como los catálogos.
"""

from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import CATALOG_ID, UTC_DATETIME, Base, Timestamps


class PrivacyNotice(Timestamps, Base):
    __tablename__ = "privacy_notice"

    id: Mapped[int] = mapped_column(CATALOG_ID, primary_key=True)
    version: Mapped[str] = mapped_column(String(20), unique=True)
    document_path: Mapped[str] = mapped_column(String(255))
    effective_from: Mapped[datetime] = mapped_column(UTC_DATETIME)
