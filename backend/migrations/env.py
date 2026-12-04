"""Alembic: compares the models (app/database/models) with MySQL and applies migrations.

Signs in as ondressme_migrator, using MIGRATIONS_DATABASE_URL from backend/.env.
Run from backend/:  alembic upgrade head
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

import app.database.models  # noqa: F401  registers every table in Base.metadata
from app.core.config import settings
from app.database.base import Base, render_item

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

COMPARE = {
    "target_metadata": Base.metadata,
    "render_item": render_item,
    "compare_type": True,  # also detect type changes, e.g. VARCHAR(80) -> VARCHAR(120)
}


def database_url() -> str:
    if not settings.migrations_database_url:
        raise RuntimeError("MIGRATIONS_DATABASE_URL is missing in backend/.env (see docs/database.md)")
    return settings.migrations_database_url


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: prints the SQL instead of running it. Useful to review a migration."""
    context.configure(url=database_url(), literal_binds=True, dialect_opts={"paramstyle": "named"}, **COMPARE)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, **COMPARE)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
