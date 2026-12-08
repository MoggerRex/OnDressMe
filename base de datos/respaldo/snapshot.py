"""Copia completa de OnDressMe: la base MySQL (volcado SQL) + la carpeta almacenamiento/, en un solo .tar.

export_snapshot  -> escribe el .tar con el estado de ESTA computadora.
import_snapshot  -> REESCRIBE esta computadora con un .tar: borra la base y la carpeta almacenamiento/ y pone
                    las del .tar. Antes guarda lo que había en respaldos/anterior (una sola copia anterior).
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from api.config import BACKUPS, MYSQL_CONTAINER, STORAGE

DB = "ondressme"
KEEP = "LEEME.md"  # el archivo de git de almacenamiento/: no viaja
DUMP_ARGS = "--single-transaction --routines --triggers --hex-blob --default-character-set=utf8mb4"


class SnapshotError(Exception):
    pass


def _mysql(args: str, *, stdin=None, stdout=None) -> None:
    """Corre un cliente de MySQL dentro del contenedor, con la contraseña root que el contenedor ya tiene."""
    command = ["docker", "exec", "-i", MYSQL_CONTAINER, "sh", "-c", f'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" {args}']
    try:
        done = subprocess.run(command, stdin=stdin, stdout=stdout, stderr=subprocess.PIPE)
    except FileNotFoundError as error:
        raise SnapshotError("No se encontró Docker. ¿Está instalado y abierto?") from error
    if done.returncode:
        raise SnapshotError(f"MySQL ({MYSQL_CONTAINER}) falló: {done.stderr.decode('utf-8', 'replace').strip()[-400:]}")


def dump_database(path: Path) -> None:
    with open(path, "wb") as out:
        _mysql(f"mysqldump -uroot {DUMP_ARGS} {DB}", stdout=out)


def load_database(dump: Path) -> None:
    _mysql(f'mysql -uroot -e "DROP DATABASE IF EXISTS {DB}; CREATE DATABASE {DB} CHARACTER SET utf8mb4;"')
    with open(dump, "rb") as source:
        _mysql(f"mysql -uroot --default-character-set=utf8mb4 {DB}", stdin=source)


def _storage_children() -> list[Path]:
    return [p for p in STORAGE.iterdir() if p.name != KEEP] if STORAGE.is_dir() else []


def export_snapshot(dest: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        dump = Path(tmp) / "dump.sql"
        dump_database(dump)
        manifest = {"version": 1, "createdAt": datetime.now(timezone.utc).isoformat(), "host": socket.gethostname(),
                    "dumpBytes": dump.stat().st_size}
        manifest_file = Path(tmp) / "manifest.json"
        manifest_file.write_text(json.dumps(manifest))
        with tarfile.open(dest, "w") as tar:  # sin comprimir: los GLB ya vienen comprimidos
            tar.add(manifest_file, arcname="manifest.json")
            tar.add(dump, arcname="dump.sql")
            for child in _storage_children():
                tar.add(child, arcname=f"almacenamiento/{child.name}")
    return manifest


def _safe_extract(archive: Path, target: Path) -> None:
    """Extrae solo manifest.json, dump.sql y almacenamiento/**: sin enlaces, rutas absolutas ni '..'."""
    root = target.resolve()
    with tarfile.open(archive) as tar:
        for member in tar:
            name = member.name
            allowed = name in ("manifest.json", "dump.sql") or name == "almacenamiento" or name.startswith("almacenamiento/")
            if not allowed or not (member.isfile() or member.isdir()):
                raise SnapshotError(f"El archivo de copia trae algo no permitido: {name!r}.")
            if not (root / name).resolve().is_relative_to(root):
                raise SnapshotError(f"El archivo de copia trae una ruta insegura: {name!r}.")
            tar.extract(member, target, filter="data")
    if not (target / "dump.sql").is_file():
        raise SnapshotError("El archivo de copia no trae dump.sql: no es una copia de OnDressMe.")


def import_snapshot(archive: Path) -> dict:
    STORAGE.mkdir(parents=True, exist_ok=True)
    staging = STORAGE.parent / ".respaldo-entrante"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    try:
        _safe_extract(archive, staging)
        manifest = json.loads((staging / "manifest.json").read_text()) if (staging / "manifest.json").is_file() else {}
        previous = BACKUPS / "anterior"
        shutil.rmtree(previous, ignore_errors=True)
        (previous / "almacenamiento").mkdir(parents=True)
        dump_database(previous / "dump.sql")  # lo que había, por si la copia nueva era la equivocada
        try:
            load_database(staging / "dump.sql")
        except SnapshotError:
            load_database(previous / "dump.sql")  # no deja la base a medias
            raise
        for child in _storage_children():
            shutil.move(str(child), previous / "almacenamiento" / child.name)
        new_files = staging / "almacenamiento"
        for child in (new_files.iterdir() if new_files.is_dir() else []):
            shutil.move(str(child), STORAGE / child.name)
        return {"from": manifest, "previous": str(previous)}
    finally:
        shutil.rmtree(staging, ignore_errors=True)
