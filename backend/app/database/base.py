"""Base de todas las tablas y columnas que comparten muchas de ellas.

Las convenciones vienen de docs/diccionario-datos.md, sección 1. Cada modelo hereda de `Base`
y de los mixins que necesite:

    class Garment(PublicUuid, Timestamps, SoftDelete, Base): ...
"""

import uuid
from datetime import datetime

from sqlalchemy import MetaData, text
from sqlalchemy.dialects.mysql import BIGINT, BINARY, DATETIME, SMALLINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# Nombres explícitos de restricciones, para que una migración posterior pueda encontrarlas y cambiarlas.
# MySQL siempre llama PRIMARY a la llave primaria; "pk" solo importa en otros motores.
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}

# Tipos para llaves: `id` y toda llave foránea que apunte a él deben coincidir exactamente.
ID = BIGINT(unsigned=True)
CATALOG_ID = SMALLINT(unsigned=True)
UTC_DATETIME = DATETIME(fsp=6)  # microsegundos; el servidor corre en UTC (docker-compose.yml)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def new_uuid7() -> uuid.UUID:
    """UUIDv7: empieza con la hora, así las filas nuevas van al final del índice y no en lugares al azar."""
    if hasattr(uuid, "uuid7"):  # Python 3.14+
        return uuid.uuid7()
    import os
    import time

    milliseconds = time.time_ns() // 1_000_000
    value = bytearray(milliseconds.to_bytes(6, "big") + os.urandom(10))
    value[6] = 0x70 | (value[6] & 0x0F)  # versión 7
    value[8] = 0x80 | (value[8] & 0x3F)  # variante RFC 4122
    return uuid.UUID(bytes=bytes(value))


class UuidBinary(TypeDecorator):
    """Guarda un uuid.UUID como BINARY(16): 16 bytes en lugar de 36 caracteres."""

    impl = BINARY
    cache_ok = True

    def __init__(self) -> None:
        super().__init__(length=16)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        # También acepta texto ("01a2...-..."), p. ej. un uuid guardado en el input de un job.
        return (value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))).bytes

    def process_result_value(self, value, dialect):
        return None if value is None else uuid.UUID(bytes=value)


class PublicUuid:
    """Tablas [uuid]: el identificador que muestra la API. `id` nunca sale del backend."""

    uuid: Mapped[uuid.UUID] = mapped_column(UuidBinary(), unique=True, default=new_uuid7)


class Timestamps:
    """MySQL llena ambas columnas, así son correctas incluso si una fila se cambia fuera de la API."""

    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, server_default=text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(
        UTC_DATETIME, server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
    )


class SoftDelete:
    """Tablas [soft delete]: NULL = activo."""

    deleted_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)


def render_item(type_, obj, autogen_context):
    """Alembic: escribe UuidBinary en las migraciones como un tipo normal de MySQL.

    Las migraciones no deben importar código de la app: si un día se renombra UuidBinary, las viejas fallarían.
    """
    if type_ == "type" and isinstance(obj, UuidBinary):
        autogen_context.imports.add("from sqlalchemy.dialects import mysql")
        return "mysql.BINARY(length=16)"
    return False
