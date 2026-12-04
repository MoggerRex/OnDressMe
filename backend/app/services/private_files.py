"""Archivos privados de usuarios (capturas de outfits; después, recortes de prendas).

Viven en settings.private_storage_path, que NO se publica en /storage. Las rutas guardadas en la
base son relativas a esa carpeta y las elige el backend, nunca el usuario.
"""

from pathlib import Path

from app.core.config import settings

# Firma de los primeros bytes: el tipo real del archivo, no lo que diga el navegador.
SIGNATURES = {
    "png": lambda head: head.startswith(b"\x89PNG\r\n\x1a\n"),
    "jpg": lambda head: head.startswith(b"\xff\xd8\xff"),
    "webp": lambda head: head[:4] == b"RIFF" and head[8:12] == b"WEBP",
}


def image_extension(data: bytes) -> str | None:
    for extension, matches in SIGNATURES.items():
        if matches(data[:12]):
            return extension
    return None


def _resolve(relative_path: str) -> Path | None:
    """Ruta absoluta dentro de la carpeta privada, o None si intenta salir de ella (p. ej. '../')."""
    root = Path(settings.private_storage_path).resolve()
    path = (root / relative_path).resolve()
    return path if path.is_relative_to(root) else None


def save(relative_path: str, data: bytes) -> None:
    path = _resolve(relative_path)
    if path is None:
        raise ValueError("Path outside private storage")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def open_path(relative_path: str | None) -> Path | None:
    path = _resolve(relative_path) if relative_path else None
    return path if path is not None and path.is_file() else None


def remove(relative_path: str | None) -> None:
    path = open_path(relative_path)
    if path is not None:
        path.unlink()
