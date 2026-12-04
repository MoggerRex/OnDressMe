"""`consent`: prueba de que alguien aceptó una versión del aviso para un uso. Ver docs/diccionario-datos.md, sección 3.

Las filas no se borran ni se editan, salvo revoked_at: son evidencia legal (LFPDPPP arts. 7 y 8).
Aceptar de nuevo crea otra fila.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import CATALOG_ID, ID, UTC_DATETIME, Base, Timestamps

PURPOSES = ("general", "face_photo", "body_photo_avatar")


class Consent(Timestamps, Base):
    __tablename__ = "consent"
    __table_args__ = (
        CheckConstraint(f"purpose IN {PURPOSES}", name="purpose"),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= granted_at", name="revoked_after_granted"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"))
    # CATALOG_ID: debe ser del mismo tipo que privacy_notice.id, si no MySQL rechaza la llave foránea.
    privacy_notice_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("privacy_notice.id"))
    purpose: Mapped[str] = mapped_column(String(30))
    granted_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    revoked_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
