"""`account_token`: enlaces de un solo uso que se mandan por correo. Ver docs/diccionario-datos.md, sección 3.

El token real (secrets.token_urlsafe) solo viaja en el correo. Aquí se guarda su SHA-256:
quien robe la base no puede usar los enlaces.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.dialects.mysql import BINARY
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, UTC_DATETIME, Base, Timestamps

TOKEN_TYPES = ("verify_email", "change_email", "reset_password")


class AccountToken(Timestamps, Base):
    __tablename__ = "account_token"
    __table_args__ = (
        CheckConstraint(f"type IN {TOKEN_TYPES}", name="type"),
        # new_email existe solo en change_email: los dos lados del "=" son verdadero o falso a la vez.
        CheckConstraint("(type = 'change_email') = (new_email IS NOT NULL)", name="new_email"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"))
    type: Mapped[str] = mapped_column(String(20))
    new_email: Mapped[str | None] = mapped_column(String(254))
    token_hash: Mapped[bytes] = mapped_column(BINARY(32), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    used_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
