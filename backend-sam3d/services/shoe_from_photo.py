"""Zapato 3D a partir de la foto de un zapato (Stable Fast 3D).

Flujo: foto -> proceso aparte con el Python de SF3D (sf3d_runner.py: recorte + malla con
textura) -> canonicalize_shoe (escala real, punta hacia +Z, suela en Y=0, centrado) -> GLB
de un solo zapato, que shoe_fit.fit_shoes ajusta a los pies del maniquí y espeja para el otro.

SF3D corre fuera de este servidor porque necesita su propio entorno (torch, transformers,
extensiones C++) y porque SAM 3D Body ya ocupa casi toda la VRAM de 6 GB: el proceso se abre
solo mientras se genera el zapato, usa la CPU por defecto y libera todo al terminar.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import tempfile
import threading
from io import BytesIO
from pathlib import Path

import numpy as np
import trimesh

from services.garment_pipeline import GarmentPipelineError
from services.shoe_fit import support_plane

logger = logging.getLogger(__name__)

SF3D_HOME = Path(os.environ.get("ONDRESSME_SF3D_HOME", Path.home() / ".cache" / "ondressme-sf3d"))
SF3D_PYTHON = Path(
    os.environ.get(
        "ONDRESSME_SF3D_PYTHON",
        SF3D_HOME / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"),
    )
)
SF3D_DEVICE = os.environ.get("ONDRESSME_SF3D_DEVICE", "cpu")  # "cuda" solo si sobra VRAM
SF3D_TIMEOUT_SECONDS = int(os.environ.get("ONDRESSME_SF3D_TIMEOUT", "1500"))
RUNNER = Path(__file__).resolve().parent / "sf3d_runner.py"
CACHE_DIR = SF3D_HOME / "shoe_cache"  # fuera del repositorio: no se versiona
MAX_PHOTO_BYTES = 20 * 1024 * 1024

SHOE_LENGTH_METERS = 0.285  # zapato adulto (talla ~42); shoe_fit lo reajusta al pie del maniquí
_generation_lock = threading.Lock()  # un zapato a la vez: la CPU y la RAM no dan para dos

_IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF8", b"BM")


def looks_like_photo(contents: bytes) -> bool:
    """True si los bytes son una imagen (JPG, PNG, WEBP, AVIF, HEIC...) y no una malla GLB/OBJ."""
    head = bytes(contents[:16])
    if head.startswith(_IMAGE_SIGNATURES):
        return True
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return True
    return head[4:8] == b"ftyp" and head[8:12] in {b"avif", b"avis", b"heic", b"heix", b"mif1", b"msf1"}


def available() -> bool:
    return SF3D_PYTHON.is_file() and (SF3D_HOME / "weights" / "model.safetensors").is_file()


def level_sole(points: np.ndarray) -> np.ndarray:
    """Giro 3x3 que deja la suela horizontal (cabeceo y alabeo), con Y hacia arriba.

    SF3D reconstruye el zapato con la perspectiva de la foto y su suela sale inclinada: se
    ajusta el plano de apoyo (shoe_fit.support_plane) y se gira hasta dejarlo horizontal.
    """
    normal, _ = support_plane(points)
    up = np.array([0.0, 1.0, 0.0])
    cross = np.cross(normal, up)
    sine = float(np.linalg.norm(cross))
    if sine < 1e-9:
        return np.eye(3)
    skew = np.array([[0, -cross[2], cross[1]], [cross[2], 0, -cross[0]], [-cross[1], cross[0], 0]])
    return np.eye(3) + skew + skew @ skew * ((1.0 - float(normal @ up)) / sine**2)


def canonicalize_shoe(scene: trimesh.Scene, length: float = SHOE_LENGTH_METERS) -> trimesh.Scene:
    """Zapato de SF3D (Y arriba, largo en cualquier dirección del suelo) listo para shoe_fit.

    Nivela la suela (SF3D la saca inclinada), gira para que la punta mire a +Z, escala al largo de un zapato real, pone la suela en
    Y=0 y centra la huella en X/Z. La punta es el extremo más bajo (el cuello del talón
    sube); la textura se conserva porque solo se mueven los vértices.
    """
    geometries = [g for g in scene.dump() if isinstance(g, trimesh.Trimesh) and len(g.faces)]
    if not geometries:
        raise GarmentPipelineError("SF3D no devolvió una malla de zapato.")
    points = np.concatenate([np.asarray(g.vertices, dtype=np.float64) for g in geometries])
    if not np.isfinite(points).all():
        raise GarmentPipelineError("La malla del zapato tiene vértices inválidos.")

    level = level_sole(points)  # la suela queda horizontal: el zapato pisa plano
    points = points @ level.T
    xz = points[:, [0, 2]]
    mean = xz.mean(axis=0)
    eigenvalues, eigenvectors = np.linalg.eigh(np.cov((xz - mean).T))
    axis = eigenvectors[:, int(np.argmax(eigenvalues))]
    along = (xz - mean) @ axis
    t_min, t_max = float(along.min()), float(along.max())
    if t_max - t_min <= 1e-9:
        raise GarmentPipelineError("La malla del zapato no tiene longitud válida.")
    span = t_max - t_min
    heel_side = points[along <= t_min + 0.2 * span, 1].mean()
    toe_side = points[along >= t_max - 0.2 * span, 1].mean()
    forward = axis if toe_side <= heel_side else -axis  # la punta es el extremo más bajo

    # Giro sobre Y que lleva `forward` (en X/Z) a +Z.
    angle = np.arctan2(forward[0], forward[1])
    cos, sin = np.cos(angle), np.sin(angle)
    rotation = np.array([[cos, 0.0, -sin], [0.0, 1.0, 0.0], [sin, 0.0, cos]])
    rotated = points @ rotation.T
    transform = rotation @ level
    scale = length / float(np.ptp(rotated[:, 2]))
    centre = np.array([(rotated[:, 0].min() + rotated[:, 0].max()) / 2, rotated[:, 1].min(),
                       (rotated[:, 2].min() + rotated[:, 2].max()) / 2])

    result = trimesh.Scene()
    for geometry in geometries:
        fixed = geometry.copy()
        fixed.vertices = (np.asarray(geometry.vertices, dtype=np.float64) @ transform.T - centre) * scale
        result.add_geometry(fixed)
    return result


def _run_sf3d(photo: bytes, work: Path) -> bytes:
    if not available():
        raise GarmentPipelineError(
            "Falta SF3D (entorno y pesos de stable-fast-3d). Sigue la sección de zapatos "
            "desde foto de docs/instalacion.md, o sube el zapato como GLB."
        )
    source, raw, info = work / "foto", work / "crudo.glb", work / "datos.json"
    source.write_bytes(photo)
    command = [str(SF3D_PYTHON), str(RUNNER), "--image", str(source), "--out-glb", str(raw),
               "--out-json", str(info), "--device", SF3D_DEVICE]
    env = {**os.environ, "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "PYTHONUTF8": "1"}
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=SF3D_TIMEOUT_SECONDS, env=env)
    except subprocess.TimeoutExpired as error:
        raise GarmentPipelineError("SF3D tardó demasiado generando el zapato.") from error
    if done.returncode != 0 or not raw.is_file():
        tail = (done.stderr or done.stdout or "").strip().splitlines()[-1:] or ["sin detalle"]
        logger.error("SF3D falló (%s): %s", done.returncode, done.stderr[-2000:])
        if "No se encontró un zapato" in (done.stderr or ""):
            raise GarmentPipelineError("No se encontró un zapato en la foto. Usa una foto de un solo zapato, de lado.")
        raise GarmentPipelineError(f"SF3D no pudo generar el zapato: {tail[0]}")
    try:
        logger.info("SF3D: %s", json.loads(info.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return raw.read_bytes()


def shoe_glb_from_photo(photo: bytes) -> bytes:
    """GLB de un zapato listo para shoe_fit. El mismo foto da siempre los mismos bytes
    (se guarda en caché), así la biblioteca de prendas lo reconoce como el mismo zapato."""
    if not photo or len(photo) > MAX_PHOTO_BYTES:
        raise GarmentPipelineError("La foto del zapato está vacía o pesa más de 20 MB.")
    key = hashlib.sha256(photo).hexdigest()
    cached = CACHE_DIR / f"{key}.glb"
    if cached.is_file():
        return cached.read_bytes()
    with _generation_lock:
        if cached.is_file():
            return cached.read_bytes()
        with tempfile.TemporaryDirectory(prefix="sf3d-") as folder:
            raw = _run_sf3d(photo, Path(folder))
        try:
            scene = trimesh.load(BytesIO(raw), file_type="glb", force="scene")
        except Exception as error:
            raise GarmentPipelineError("SF3D devolvió un GLB ilegible.") from error
        glb = canonicalize_shoe(scene).export(file_type="glb")
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(glb)
        return glb
