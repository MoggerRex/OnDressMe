"""`store`: marca o negocio. Ver docs/diccionario-datos.md, sección 3."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import ID, Base, PublicUuid, Timestamps
from app.database.models._profile import ProfileImages, profile_constraints

if TYPE_CHECKING:
    from app.database.models.account import Account


class Store(PublicUuid, Timestamps, ProfileImages, Base):
    __tablename__ = "store"
    __table_args__ = profile_constraints()

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(500))

    account: Mapped["Account"] = relationship(back_populates="store")
