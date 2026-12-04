"""`account`: cómo inicia sesión alguien. Ver docs/diccionario-datos.md, sección 3."""

from datetime import datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, UTC_DATETIME, Base, PublicUuid, SoftDelete, Timestamps

ACCOUNT_TYPES = ("personal", "store")


class Account(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "account"
    __table_args__ = (
        # El nombre "type" se vuelve ck_account_type por la convención de nombres de base.py.
        CheckConstraint(f"type IN {ACCOUNT_TYPES}", name="type"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    type: Mapped[str] = mapped_column(String(10))
    # El backend lo guarda en minúsculas. El índice único además ignora mayúsculas (utf8mb4_0900_ai_ci).
    email: Mapped[str] = mapped_column(String(254), unique=True)
    # Hash Argon2id, nunca la contraseña.
    password_hash: Mapped[str] = mapped_column(String(255))
    email_verified_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    # Formato +525512345678 (E.164: máximo 15 dígitos más "+").
    phone: Mapped[str | None] = mapped_column(String(16))
