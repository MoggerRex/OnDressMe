"""`friendship`, `plan` y `plan_participant`: lo social. Ver docs/diccionario-datos.md, sección 8.

No se guardan mensajes. Quién está en línea vive en Redis.
Lo revisa el backend: los invitados a un plan son amigos del anfitrión, y el anfitrión no se invita a sí mismo.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import ID, UTC_DATETIME, Base, PublicUuid, SoftDelete, Timestamps

if TYPE_CHECKING:
    from app.database.models.outfit import Outfit

FRIENDSHIP_STATUSES = ("pending", "accepted", "rejected")
PARTICIPANT_STATUSES = ("invited", "accepted", "declined")


class Friendship(Timestamps, Base):
    __tablename__ = "friendship"
    __table_args__ = (
        CheckConstraint(f"status IN {FRIENDSHIP_STATUSES}", name="status"),
        CheckConstraint("requester_id <> addressee_id", name="not_self"),
        # Una solicitud respondida tiene fecha de respuesta, y una pendiente no.
        CheckConstraint("(status = 'pending') = (responded_at IS NULL)", name="responded_at"),
        # Índice funcional: indexa (id menor, id mayor), así Ana→Bo y Bo→Ana dan la misma llave
        # y MySQL rechaza la segunda. Un UNIQUE normal sobre las dos columnas no lo detectaría.
        Index(
            "uq_friendship_pair",
            func.least(text("requester_id"), text("addressee_id")),
            func.greatest(text("requester_id"), text("addressee_id")),
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    # CASCADE: una amistad no tiene archivos; si la persona se borra de verdad, sobra.
    requester_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id", ondelete="CASCADE"))
    addressee_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    responded_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)


class Plan(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    host_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id"))
    title: Mapped[str] = mapped_column(String(80))
    # Obligatorio al crear (lo pide el backend); SET NULL si el outfit se borra de verdad.
    outfit_id: Mapped[int | None] = mapped_column(ID, ForeignKey("outfit.id", ondelete="SET NULL"))
    starts_at: Mapped[datetime] = mapped_column(UTC_DATETIME)

    outfit: Mapped["Outfit | None"] = relationship()
    participants: Mapped[list["PlanParticipant"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", passive_deletes=True
    )


class PlanParticipant(Base):
    """Puente con datos propios (estado y outfit), por eso tiene clase."""

    __tablename__ = "plan_participant"
    __table_args__ = (CheckConstraint(f"status IN {PARTICIPANT_STATUSES}", name="status"),)

    plan_id: Mapped[int] = mapped_column(ID, ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True)
    person_id: Mapped[int] = mapped_column(ID, ForeignKey("person.id", ondelete="CASCADE"), primary_key=True)
    # Qué va a usar. SET NULL si ese outfit se borra de verdad.
    outfit_id: Mapped[int | None] = mapped_column(ID, ForeignKey("outfit.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'invited'"))

    plan: Mapped["Plan"] = relationship(back_populates="participants")
