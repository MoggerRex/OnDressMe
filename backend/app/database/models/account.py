"""`account`: cómo inicia sesión alguien. Ver docs/diccionario-datos.md, sección 3."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import ID, UTC_DATETIME, Base, PublicUuid, SoftDelete, Timestamps

if TYPE_CHECKING:
    from app.database.models.person import Person
    from app.database.models.store import Store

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

    # Según `type`, una cuenta tiene person o store; el backend impide que tenga los dos.
    # passive_deletes="all": al borrar la cuenta, SQLAlchemy no toca person/store y deja que
    # la llave foránea de MySQL (RESTRICT) lo impida. Borrar una cuenta es un proceso del backend.
    person: Mapped["Person | None"] = relationship(back_populates="account", passive_deletes="all")
    store: Mapped["Store | None"] = relationship(back_populates="account", passive_deletes="all")
