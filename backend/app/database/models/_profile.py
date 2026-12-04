"""Columnas y reglas de perfil que comparten `person` y `store` (foto y banner)."""

from sqlalchemy import CHAR, CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column


class ProfileImages:
    # Rutas relativas al storage del servidor; el archivo nunca va en la base.
    photo_path: Mapped[str | None] = mapped_column(String(255))
    banner_path: Mapped[str | None] = mapped_column(String(255))
    # Banner de color liso, "#a1b2c3". El backend lo guarda en minúsculas.
    banner_color_hex: Mapped[str | None] = mapped_column(CHAR(7))


def profile_constraints() -> tuple[CheckConstraint, ...]:
    """Reglas que MySQL revisa en cada INSERT y UPDATE. Cada tabla las agrega en su __table_args__."""
    return (
        # Banner de imagen O de color, nunca los dos.
        CheckConstraint("banner_path IS NULL OR banner_color_hex IS NULL", name="one_banner"),
        CheckConstraint("banner_color_hex REGEXP '^#[0-9a-fA-F]{6}$'", name="banner_color_hex"),
    )
