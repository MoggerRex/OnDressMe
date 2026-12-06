"""Archivos de los usuarios en la carpeta de almacenamiento. La base guarda rutas relativas a ella,
así la carpeta se puede mover a otra computadora sin tocar la base."""
import os
import shutil
from pathlib import Path

from fastapi import HTTPException, UploadFile

from api.config import STORAGE


def person_folder(person_uuid: str) -> Path:
    return STORAGE / "personas" / person_uuid


def write(path: Path, data: bytes) -> str:
    """Escribe el archivo completo o nada (un corte a la mitad no deja un GLB roto) y da su ruta relativa."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(data)
    os.replace(partial, path)
    return path.relative_to(STORAGE).as_posix()


def absolute(relative: str | None) -> Path:
    if not relative:
        raise HTTPException(status_code=404, detail="File not found.")
    path = (STORAGE / relative).resolve()
    if STORAGE.resolve() not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return path


def remove_folder(path: Path) -> None:
    if path.resolve().is_relative_to(STORAGE.resolve()) and path.is_dir():
        shutil.rmtree(path, ignore_errors=True)


async def read_upload(upload: UploadFile, max_mb: int, magic: bytes | tuple[bytes, ...], what: str) -> bytes:
    data = await upload.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"The {what} must be under {max_mb} MB.")
    if not data.startswith(magic):
        raise HTTPException(status_code=422, detail=f"The {what} is not a valid file.")
    return data
