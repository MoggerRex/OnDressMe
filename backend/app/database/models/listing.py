"""`listing` y `listing_photo`: publicaciones del marketplace. Ver docs/diccionario-datos.md, sección 7.

Una publicación es una foto del momento: título, tipo, talla y marca se copian de la prenda a propósito,
para que editar el clóset no cambie una venta ya publicada.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CHAR, Boolean, CheckConstraint, ForeignKey, Index, Numeric, String, UniqueConstraint, false, text, true
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import CATALOG_ID, ID, Base, PublicUuid, SoftDelete, Timestamps

if TYPE_CHECKING:
    from app.database.models.account import Account
    from app.database.models.garment_catalog import GarmentType, Size

CONDITIONS = ("new_with_tags", "like_new", "very_good", "good", "fair")
STATUSES = ("draft", "published", "sold", "withdrawn")


class Listing(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "listing"
    __table_args__ = (
        CheckConstraint(f"item_condition IN {CONDITIONS}", name="item_condition"),
        CheckConstraint(f"status IN {STATUSES}", name="status"),
        CheckConstraint("price > 0", name="price"),
        # Monedas aceptadas. Agregar una es una migración nueva que cambia esta lista.
        CheckConstraint("currency IN ('MXN')", name="currency"),
        # El comprador necesita al menos una forma de contacto.
        CheckConstraint("shows_phone OR shows_email", name="has_contact"),
        # Índice para el feed del marketplace: "publicadas, las más nuevas primero".
        Index(None, "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # Vendedor: una persona o una tienda, por eso apunta a account y no a person.
    account_id: Mapped[int] = mapped_column(ID, ForeignKey("account.id"))
    # SET NULL: si la prenda se borra de verdad, la publicación sigue existiendo como registro
    # (p. ej. una venta ya hecha) y solo pierde el enlace al clóset.
    garment_id: Mapped[int | None] = mapped_column(ID, ForeignKey("garment.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(1000))
    garment_type_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("garment_type.id"))
    size_id: Mapped[int] = mapped_column(CATALOG_ID, ForeignKey("size.id"))
    brand: Mapped[str | None] = mapped_column(String(80))
    # "item_condition" y no "condition": CONDITION es palabra reservada.
    item_condition: Mapped[str] = mapped_column(String(15))
    # DECIMAL y nunca FLOAT para dinero: 0.1 + 0.2 en FLOAT no da exactamente 0.3.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'MXN'"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'draft'"))
    # El teléfono y el correo se leen de account; aquí solo si se muestran.
    shows_phone: Mapped[bool] = mapped_column(Boolean, server_default=false())
    shows_email: Mapped[bool] = mapped_column(Boolean, server_default=true())

    account: Mapped["Account"] = relationship()  # quién vende (persona o tienda)
    garment_type: Mapped["GarmentType"] = relationship()
    size: Mapped["Size"] = relationship()
    photos: Mapped[list["ListingPhoto"]] = relationship(back_populates="listing", order_by="ListingPhoto.sort_order")


class ListingPhoto(Timestamps, Base):
    __tablename__ = "listing_photo"
    # Dos fotos no pueden ocupar la misma posición en una publicación.
    __table_args__ = (UniqueConstraint("listing_id", "sort_order"),)

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # RESTRICT (por defecto): cada foto es un archivo; el backend lo borra antes de borrar la fila.
    listing_id: Mapped[int] = mapped_column(ID, ForeignKey("listing.id"))
    photo_path: Mapped[str] = mapped_column(String(255))
    # 0 = portada.
    sort_order: Mapped[int] = mapped_column(TINYINT(unsigned=True))

    listing: Mapped["Listing"] = relationship(back_populates="photos")
