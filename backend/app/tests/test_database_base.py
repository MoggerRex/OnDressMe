"""Piezas compartidas de la base. No necesitan MySQL: solo revisan el lado de Python."""

import uuid
from unittest import mock

from sqlalchemy import CheckConstraint, String
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import CreateTable

from app.database import base
from app.database.base import ID, Base, PublicUuid, SoftDelete, Timestamps, UuidBinary, new_uuid7


def test_uuid_binary_round_trip():
    value = new_uuid7()
    column_type = UuidBinary()
    stored = column_type.process_bind_param(value, mysql.dialect())
    assert stored == value.bytes and len(stored) == 16
    assert column_type.process_result_value(stored, mysql.dialect()) == value
    assert column_type.process_bind_param(None, mysql.dialect()) is None


def test_fallback_uuid7_for_python_before_3_14():
    with mock.patch.object(base, "uuid", mock.Mock(wraps=uuid, spec=["UUID"])):
        values = [new_uuid7() for _ in range(3)]
    assert all(value.version == 7 for value in values)
    assert values[0].bytes[:6] <= values[-1].bytes[:6]  # empieza con la hora


def test_constraint_names_and_column_types():
    class Example(PublicUuid, Timestamps, SoftDelete, Base):
        __tablename__ = "example"
        __table_args__ = (CheckConstraint("status IN ('a', 'b')", name="status"),)
        id: Mapped[int] = mapped_column(ID, primary_key=True)
        status: Mapped[str] = mapped_column(String(10))

    try:
        ddl = str(CreateTable(Example.__table__).compile(dialect=mysql.dialect()))
        assert "uuid BINARY(16) NOT NULL" in ddl
        assert "CONSTRAINT uq_example_uuid UNIQUE (uuid)" in ddl
        assert "CONSTRAINT ck_example_status CHECK" in ddl
        assert "created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)" in ddl
        assert "ON UPDATE CURRENT_TIMESTAMP(6)" in ddl
        assert "deleted_at DATETIME(6)," in ddl
        assert "id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT" in ddl
    finally:
        Base.metadata.remove(Example.__table__)


def test_color_variant_catalog_matches_backend_variants():
    """Las 12 variantes sembradas en la migración deben ser las mismas llaves que usa el backend."""
    from pathlib import Path

    from app.services.colorimetry.variants import VARIANTS

    migration = next((Path(__file__).resolve().parents[2] / "migrations" / "versions").glob("*avatar_and_colorimetry.py"))
    text = migration.read_text(encoding="utf-8")
    for key, variant in VARIANTS.items():
        assert f'"{key}", "{variant["name"]}"' in text


def test_no_reserved_words_as_names():
    """Convención: ninguna tabla ni columna se llama como una palabra reservada (pasó con size.system)."""
    from sqlalchemy.dialects.mysql.reserved_words import RESERVED_WORDS_MYSQL

    import app.database.models  # noqa: F401  registra todas las tablas

    names = [table.name for table in Base.metadata.tables.values()]
    names += [f"{table.name}.{column.name}" for table in Base.metadata.tables.values() for column in table.columns]
    reserved = [name for name in names if name.split(".")[-1].lower() in RESERVED_WORDS_MYSQL]
    assert reserved == []
