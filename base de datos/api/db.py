"""Conexión a MySQL. Cada petición corre en una transacción: se confirma al terminar o se deshace si falla."""
from typing import Annotated, Iterator

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from api.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)


def _connection() -> Iterator[Connection]:
    with engine.begin() as connection:
        yield connection


DB = Annotated[Connection, Depends(_connection)]
