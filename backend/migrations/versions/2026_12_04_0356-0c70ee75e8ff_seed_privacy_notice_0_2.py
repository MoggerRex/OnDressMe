"""seed privacy notice 0.2

Revision ID: 0c70ee75e8ff
Revises: 1aeefd93ef56
Create Date: 2026-12-04 03:56:55.308939+00:00

"""
from datetime import datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0c70ee75e8ff'
down_revision: Union[str, Sequence[str], None] = '1aeefd93ef56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Migración solo de datos: registra la versión del aviso que acepta quien se registra.
# Es un borrador (docs/aviso-privacidad.md) para la presentación; una versión nueva = otra migración.
VERSION = "0.2"


def upgrade() -> None:
    """Upgrade schema."""
    notice = sa.table(
        "privacy_notice",
        sa.column("version", sa.String),
        sa.column("document_path", sa.String),
        sa.column("effective_from", sa.DateTime),
    )
    op.bulk_insert(notice, [
        {"version": VERSION, "document_path": "legal/aviso-privacidad-0.2.md", "effective_from": datetime(2026, 12, 3)},
    ])


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(sa.text("DELETE FROM privacy_notice WHERE version = :v").bindparams(v=VERSION))
