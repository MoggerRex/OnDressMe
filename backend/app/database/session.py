"""Conexión de la API a MySQL. Entra como ondressme_app, que no puede modificar tablas."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import settings


@lru_cache
def get_engine() -> Engine:
    # Se crea al primer uso, así la API y las pruebas arrancan aunque no haya base de datos.
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL falta en backend/.env (ver docs/base-datos.md)")
    # pre_ping: prueba cada conexión antes de usarla; MySQL cierra las inactivas tras 8 horas.
    return create_engine(settings.database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión por petición. Cada endpoint llama session.commit() él mismo."""
    with Session(get_engine()) as session:
        try:
            yield session
        except Exception:
            # Un error a medio camino no debe dejar cambios a medias en la sesión.
            session.rollback()
            raise
