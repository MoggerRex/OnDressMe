"""Base for every table and the columns many tables share.

The conventions come from docs/data-dictionary.md, section 1. Every model inherits from `Base`,
plus the mixins it needs:

    class Garment(PublicUuid, Timestamps, SoftDelete, Base): ...
"""

import uuid
from datetime import datetime

from sqlalchemy import MetaData, text
from sqlalchemy.dialects.mysql import BIGINT, BINARY, DATETIME, SMALLINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# Explicit constraint names, so a later migration can find and change them.
# MySQL always calls the primary key PRIMARY, so "pk" only matters for other engines.
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}

# Column types for keys: `id` and every foreign key that points to it must match exactly.
ID = BIGINT(unsigned=True)
CATALOG_ID = SMALLINT(unsigned=True)
UTC_DATETIME = DATETIME(fsp=6)  # microseconds; the server runs in UTC (docker-compose.yml)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def new_uuid7() -> uuid.UUID:
    """UUIDv7: starts with the time, so new rows land at the end of the index instead of at random."""
    if hasattr(uuid, "uuid7"):  # Python 3.14+
        return uuid.uuid7()
    import os
    import time

    milliseconds = time.time_ns() // 1_000_000
    value = bytearray(milliseconds.to_bytes(6, "big") + os.urandom(10))
    value[6] = 0x70 | (value[6] & 0x0F)  # version 7
    value[8] = 0x80 | (value[8] & 0x3F)  # RFC 4122 variant
    return uuid.UUID(bytes=bytes(value))


class UuidBinary(TypeDecorator):
    """Stores a uuid.UUID as BINARY(16): 16 bytes instead of 36 characters."""

    impl = BINARY
    cache_ok = True

    def __init__(self) -> None:
        super().__init__(length=16)

    def process_bind_param(self, value, dialect):
        return None if value is None else value.bytes

    def process_result_value(self, value, dialect):
        return None if value is None else uuid.UUID(bytes=value)


class PublicUuid:
    """[uuid] tables: the identifier the API shows. `id` never leaves the backend."""

    uuid: Mapped[uuid.UUID] = mapped_column(UuidBinary(), unique=True, default=new_uuid7)


class Timestamps:
    """MySQL fills both columns itself, so they are right even for rows changed outside the API."""

    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, server_default=text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(
        UTC_DATETIME, server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
    )


class SoftDelete:
    """[soft delete] tables: NULL = active."""

    deleted_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)


def render_item(type_, obj, autogen_context):
    """Alembic: write UuidBinary in migrations as a plain MySQL type.

    Migrations must not import app code: if UuidBinary is renamed one day, old migrations would break.
    """
    if type_ == "type" and isinstance(obj, UuidBinary):
        autogen_context.imports.add("from sqlalchemy.dialects import mysql")
        return "mysql.BINARY(length=16)"
    return False
