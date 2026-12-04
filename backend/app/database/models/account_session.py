"""`account_session`: sesiones abiertas. Ver docs/diccionario-datos.md, sección 3.

El navegador guarda el token en una cookie; aquí solo su SHA-256, igual que en account_token.
"""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, UTC_DATETIME, Base, Timestamps


class AccountSession(Timestamps, Base):
    __tablename__ = "account_session"

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"))
    token_hash: Mapped[bytes] = mapped_column(BINARY(32), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    # "Cerrar sesión en todos los dispositivos" llena esta columna en todas las sesiones de la cuenta.
    revoked_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
