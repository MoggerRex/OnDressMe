"""Archivos privados de usuarios: fotos de perfil, capturas, recortes de prendas, fotos de publicaciones, modelos 3D.

Viven en settings.private_storage_path, que NO se publica en /storage. Las rutas guardadas en la
base son relativas a esa carpeta y las elige el backend, nunca el usuario. Cada endpoint que sirve
un archivo decide quién puede verlo.
"""

import shutil
from pathlib import Path

import cv2
import numpy as np

from app.core.config import settings
from app.services.errors import ApiError

MEDIA_TYPES = {".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".glb": "model/gltf-binary"}


class InvalidImage(ApiError):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(status, message)


def clean_image(data: bytes, max_side: int = 2048, quality: int = 85) -> bytes:
    """Decodifica y vuelve a codificar como WebP.

    - Rechaza lo que no sea una imagen real (el tipo lo decide el contenido, no la extensión).
    - Quita los metadatos EXIF, que pueden incluir la ubicación GPS donde se tomó la foto.
    - Aplica la rotación EXIF antes de quitarla, para que la foto no quede de lado.
    - Limita el lado mayor a `max_side` píxeles.
    """
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise InvalidImage(f"Image larger than {settings.max_upload_mb} MB", 413)
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise InvalidImage("Use a PNG, JPEG or WebP image")
    height, width = image.shape[:2]
    scale = max_side / max(height, width)
    if scale < 1:
        image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".webp", image, [cv2.IMWRITE_WEBP_QUALITY, quality])
    if not ok:
        raise InvalidImage("Could not process the image")
    return encoded.tobytes()


def store_image(stem: str, data: bytes, max_side: int = 2048) -> str:
    """Limpia la imagen y la guarda como `{stem}.webp`. Devuelve la ruta relativa para la base."""
    path = f"{stem}.webp"
    save(path, clean_image(data, max_side))
    return path


def _resolve(relative_path: str) -> Path | None:
    """Ruta absoluta dentro de la carpeta privada, o None si intenta salir de ella (p. ej. '../')."""
    root = Path(settings.private_storage_path).resolve()
    path = (root / relative_path).resolve()
    return path if path.is_relative_to(root) and path != root else None


def target(relative_path: str) -> Path:
    """Ruta donde escribir (crea las carpetas). Falla si intenta salir de la carpeta privada."""
    path = _resolve(relative_path)
    if path is None:
        raise ValueError("Path outside private storage")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def save(relative_path: str, data: bytes) -> None:
    target(relative_path).write_bytes(data)


def open_path(relative_path: str | None) -> Path | None:
    path = _resolve(relative_path) if relative_path else None
    return path if path is not None and path.is_file() else None


def media_type(path: Path) -> str:
    return MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")


def remove(relative_path: str | None) -> None:
    path = open_path(relative_path)
    if path is not None:
        path.unlink()


def remove_tree(relative_dir: str) -> None:
    """Borra una carpeta completa (p. ej. todos los archivos de una persona al cerrar su cuenta)."""
    path = _resolve(relative_dir)
    if path is not None and path.is_dir():
        shutil.rmtree(path)
