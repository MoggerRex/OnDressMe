"""Limpieza de imágenes y rutas de la carpeta privada (sin base de datos)."""

import struct

import pytest

from app.services import private_files
from app.tests.conftest import image


def with_exif(jpeg: bytes) -> bytes:
    """Agrega un bloque EXIF (APP1) como el que guardan los celulares, con texto reconocible."""
    tiff = b"II*\x00\x08\x00\x00\x00" + b"GPS-SECRET-LOCATION"
    segment = b"Exif\x00\x00" + tiff
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(segment) + 2) + segment + jpeg[2:]


def test_clean_image_removes_exif_and_returns_webp():
    original = with_exif(image(extension=".jpg"))
    assert b"GPS-SECRET-LOCATION" in original
    cleaned = private_files.clean_image(original)
    assert cleaned[:4] == b"RIFF" and cleaned[8:12] == b"WEBP"
    assert b"GPS-SECRET-LOCATION" not in cleaned and b"Exif" not in cleaned


def test_clean_image_limits_size_and_rejects_non_images():
    import cv2
    import numpy as np

    big = private_files.clean_image(image(width=3000, height=1000), max_side=600)
    assert cv2.imdecode(np.frombuffer(big, np.uint8), cv2.IMREAD_COLOR).shape[:2] == (200, 600)
    with pytest.raises(private_files.InvalidImage):
        private_files.clean_image(b"<script>alert(1)</script>")


def test_paths_cannot_leave_private_folder(private_dir):
    with pytest.raises(ValueError):
        private_files.save("../outside.txt", b"x")
    assert private_files.open_path("../../etc/passwd") is None
    private_files.save("a/b.webp", b"x")
    private_files.remove_tree("a")
    assert not (private_dir / "a").exists()
