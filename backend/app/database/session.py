"""Connection to MySQL for the API. It signs in as ondressme_app, which cannot alter tables."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import settings


@lru_cache
def get_engine() -> Engine:
    # Created on first use, so the API and the tests still start without a database.
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is missing in backend/.env (see docs/database.md)")
    # pre_ping: test each connection before use; MySQL closes idle ones after 8 hours.
    return create_engine(settings.database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request. Endpoints call session.commit() themselves."""
    with Session(get_engine()) as session:
        yield session
