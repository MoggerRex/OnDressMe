"""Alembic: compara los modelos (app/database/models) con MySQL y aplica migraciones.

Entra como ondressme_migrator, con MIGRATIONS_DATABASE_URL de backend/.env.
Correr desde backend/:  alembic upgrade head
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Column, create_engine, pool

import app.database.models  # noqa: F401  registra todas las tablas en Base.metadata
from app.core.config import settings
from app.database.base import Base, render_item

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

def include_object(obj, name, type_, reflected, compare_to):
    """Omite la comparación de índices funcionales (p. ej. uq_friendship_pair).

    Alembic no sabe leerlos de vuelta desde MySQL y propondría borrarlos y recrearlos en cada migración.
    Solo se omiten cuando existen en ambos lados (compare_to): si falta en la base, sí se crea.
    """
    if type_ == "index" and compare_to is not None:
        model_index = compare_to if reflected else obj
        if any(not isinstance(expr, Column) for expr in model_index.expressions):
            return False
    return True


COMPARE = {
    "target_metadata": Base.metadata,
    "render_item": render_item,
    "include_object": include_object,
    "compare_type": True,  # detectar también cambios de tipo, p. ej. VARCHAR(80) -> VARCHAR(120)
}


def database_url() -> str:
    if not settings.migrations_database_url:
        raise RuntimeError("MIGRATIONS_DATABASE_URL falta en backend/.env (ver docs/base-datos.md)")
    return settings.migrations_database_url


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: imprime el SQL en lugar de ejecutarlo. Útil para revisar una migración."""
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
