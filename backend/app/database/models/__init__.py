"""Aquí se importa cada modelo, para que Alembic vea todas las tablas.

Al agregar un archivo en esta carpeta, agrega su import abajo.
"""
from app.database.models.account import Account  # noqa: F401
from app.database.models.person import Person  # noqa: F401
from app.database.models.store import Store  # noqa: F401
