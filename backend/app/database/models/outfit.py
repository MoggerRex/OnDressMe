"""`outfit` y `outfit_garment`: combinaciones guardadas del clóset. Ver docs/diccionario-datos.md, sección 6.

Reglas que revisa el backend (la base no puede):
- Todas las prendas de un outfit son de la misma persona que el outfit.
- Al borrar (soft delete) una prenda, el outfit muestra las restantes. Si no queda ninguna activa,
  se llena outfit.deleted_at en la misma transacción, y la captura (image_path) se borra porque quedó vieja.
"""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, text
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import CATALOG_ID, ID, Base, PublicUuid, SoftDelete, Timestamps

if TYPE_CHECKING:
    from app.database.models.garment import Garment
    from app.database.models.garment_catalog import Occasion


class Outfit(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "outfit"

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id"))
    name: Mapped[str] = mapped_column(String(80))
    occasion_id: Mapped[int | None] = mapped_column(CATALOG_ID, ForeignKey("occasion.id"))
    # Captura del maniquí vestido: privada, muestra el cuerpo de la persona.
    image_path: Mapped[str | None] = mapped_column(String(255))

    occasion: Mapped["Occasion | None"] = relationship()
    # Ordenadas de la capa de abajo a la de arriba. cascade: quitar un item de la lista borra su fila.
    items: Mapped[list["OutfitGarment"]] = relationship(
        back_populates="outfit", order_by="OutfitGarment.layer", cascade="all, delete-orphan", passive_deletes=True
    )


class OutfitGarment(Base):
    """Tabla puente con un dato propio (layer); por eso tiene clase, a diferencia de garment_season."""

    __tablename__ = "outfit_garment"

    # Las dos llaves son "dueñas" (sin archivos), así que ambas usan CASCADE.
    outfit_id: Mapped[int] = mapped_column(ID, ForeignKey("outfit.id", ondelete="CASCADE"), primary_key=True)
    garment_id: Mapped[int] = mapped_column(ID, ForeignKey("garment.id", ondelete="CASCADE"), primary_key=True)
    # Orden de capas: 0 = la de abajo (playera), números mayores encima (chamarra).
    layer: Mapped[int] = mapped_column(TINYINT(unsigned=True), server_default=text("0"))

    outfit: Mapped["Outfit"] = relationship(back_populates="items")
    garment: Mapped["Garment"] = relationship()
