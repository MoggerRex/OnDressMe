"""`person`: datos de un usuario individual. Ver docs/diccionario-datos.md, sección 3."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import ID, Base, PublicUuid, Timestamps
from app.database.models._profile import ProfileImages, profile_constraints

if TYPE_CHECKING:  # solo para el editor; evita un import circular
    from app.database.models.account import Account


class Person(PublicUuid, Timestamps, ProfileImages, Base):
    __tablename__ = "person"
    __table_args__ = (
        *profile_constraints(),
        CheckConstraint("height_cm BETWEEN 100 AND 250", name="height_cm"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # unique=True vuelve la relación 1:1. Sin ondelete: MySQL usa RESTRICT y no deja borrar
    # la cuenta mientras exista su person; el backend borra primero (archivos incluidos).
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"), unique=True)
    # El formato (letras, números, "_" y ".") lo valida el backend.
    username: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    # Mayoría de edad la revisa el backend: un CHECK no puede usar la fecha actual.
    birth_date: Mapped[date] = mapped_column(Date)
    # Decimal y no float: 172.5 se guarda exacto.
    height_cm: Mapped[Decimal] = mapped_column(Numeric(4, 1))

    # No es columna: permite escribir person.account en Python (SQLAlchemy hace el JOIN).
    account: Mapped["Account"] = relationship(back_populates="person")
