"""`favorite_listing` y `favorite_store`: lo que una persona guarda del marketplace. Ver docs/diccionario-datos.md, sección 7.

Dos tablas en lugar de una genérica ("tipo + id"), para que MySQL pueda revisar cada llave foránea.
Las prendas propias no van aquí: usan garment.is_favorite.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, UTC_DATETIME, Base


class _FavoriteCreatedAt:
    # Para ordenar "guardados recientemente". Sin updated_at: una fila puente no se edita.
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, server_default=text("CURRENT_TIMESTAMP(6)"))


# Puentes sin archivos: ambas llaves usan CASCADE.
class FavoriteListing(_FavoriteCreatedAt, Base):
    __tablename__ = "favorite_listing"

    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id", ondelete="CASCADE"), primary_key=True)
    listing_id: Mapped[int] = mapped_column(ID, ForeignKey("listing.id", ondelete="CASCADE"), primary_key=True)


class FavoriteStore(_FavoriteCreatedAt, Base):
    __tablename__ = "favorite_store"

    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id", ondelete="CASCADE"), primary_key=True)
    store_id: Mapped[int] = mapped_column(ID, ForeignKey("store.id", ondelete="CASCADE"), primary_key=True)
