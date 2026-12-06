from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

import numpy as np
import trimesh

from services.blender_simulator import (
    _densify_scene,
    sew_lower_on_body,
    sew_shirt_on_body,
    simulate_static_garment,
)
from services.garment_pipeline import (
    UPPER_GARMENT_TYPES,
    GarmentBuildResult,
    load_garment_mesh,
    read_garment_scene,
)
from services.jacket import segment_jacket
from services.photo_texture import PhotoError, photo_garment
from services.patterns.lower_segmenter import segment_lower, segment_skirt
from services.patterns.segmenter import SegmentationError, segment
from services.patterns.service import PIECE_COLORS
from services.patterns.sewing import SewingError

logger = logging.getLogger(__name__)


_ITEM_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_BODY_ID_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_ITEM_FIELDS = (
    "id",
    "name",
    "source_filename",
    "download_filename",
    "garment_type",
    "source_sha256",
    "created_at",
    "pipeline_info",
)
_store_lock = threading.RLock()
_processing_locks: dict[str, threading.Lock] = {}


class GarmentLibraryError(RuntimeError):
    """Raised when the local garment library cannot be read or updated."""


@dataclass(frozen=True)
class GarmentLibraryResult:
    item: dict[str, str]
    file_path: Path
    pipeline_info: str
    cached: bool


def _library_root() -> Path:
    configured = os.environ.get("ONDRESSME_WARDROBE_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1] / "storage" / "wardrobe"


def _body_directory(body_fingerprint: str) -> Path:
    if not _BODY_ID_PATTERN.fullmatch(body_fingerprint):
        raise GarmentLibraryError("La huella del cuerpo no es válida.")
    return _library_root() / body_fingerprint


def body_fingerprint(
    body_mesh: trimesh.Trimesh,
    landmarks: dict[str, np.ndarray],
) -> str:
    digest = hashlib.sha256()
    digest.update(b"ondressme-body-v2-skeleton\0")
    for array in (body_mesh.vertices, body_mesh.faces):
        normalized = np.ascontiguousarray(array)
        if normalized.dtype.kind == "f":
            normalized = np.ascontiguousarray(
                np.round(normalized.astype(np.float64), decimals=5),
                dtype="<f8",
            )
        else:
            normalized = np.ascontiguousarray(normalized, dtype="<i8")
        digest.update(str(normalized.shape).encode("ascii"))
        digest.update(normalized.tobytes())

    for name in sorted(landmarks):
        points = np.ascontiguousarray(
            np.round(np.asarray(landmarks[name], dtype=np.float64), decimals=5),
            dtype="<f8",
        )
        if points.shape != (3,) or not np.isfinite(points).all():
            raise GarmentLibraryError(
                f"El ancla corporal '{name}' no contiene coordenadas válidas."
            )
        digest.update(name.encode("utf-8"))
        digest.update(points.tobytes())
    return digest.hexdigest()


def source_fingerprint(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()


def _read_items(body_id: str) -> list[dict[str, str]]:
    manifest_path = _body_directory(body_id) / "manifest.json"
    if not manifest_path.exists():
        return []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise GarmentLibraryError(
            "No se pudo leer el índice local de prendas."
        ) from error
    items = manifest.get("items") if isinstance(manifest, dict) else None
    if not isinstance(items, list) or not all(
        isinstance(item, dict)
        and all(isinstance(item.get(field), str) for field in _ITEM_FIELDS)
        and _ITEM_ID_PATTERN.fullmatch(item["id"])
        and _BODY_ID_PATTERN.fullmatch(item["source_sha256"])
        for item in items
    ):
        raise GarmentLibraryError("El índice local de prendas está dañado.")
    return items


def _artifact_path(body_id: str, item_id: str) -> Path:
    if not _ITEM_ID_PATTERN.fullmatch(item_id):
        raise GarmentLibraryError("El identificador de prenda no es válido.")
    return _body_directory(body_id) / f"{item_id}.glb"


def _source_path(body_id: str, item_id: str) -> Path | None:
    """The mesh the item was made from, kept to cut photos with its pieces."""
    found = sorted(_body_directory(body_id).glob(f"{item_id}.source.*"))
    return found[0] if found else None


def _keep_source(body_id: str, item_id: str, filename: str, contents: bytes) -> None:
    suffix = Path(PureWindowsPath(filename).name).suffix.lower()
    if suffix in (".obj", ".glb") and _source_path(body_id, item_id) is None:
        (_body_directory(body_id) / f"{item_id}.source{suffix}").write_bytes(contents)


def list_garments(body_id: str) -> list[dict[str, str]]:
    with _store_lock:
        items = _read_items(body_id)
        for item in items:
            if not _artifact_path(body_id, item["id"]).is_file():
                raise GarmentLibraryError(
                    "Falta un archivo GLB registrado en la biblioteca local."
                )
        for item in items:
            # Photos can be put on it: it is a garment whose pieces are known.
            item["texturable"] = (
                item["garment_type"] != "shoes" and _source_path(body_id, item["id"]) is not None
            )
        return sorted(
            items,
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )


def get_garment(
    body_id: str,
    item_id: str,
) -> tuple[dict[str, str], Path] | None:
    with _store_lock:
        item = next(
            (entry for entry in _read_items(body_id) if entry["id"] == item_id),
            None,
        )
        if item is None:
            return None
        file_path = _artifact_path(body_id, item_id)
        if not file_path.is_file():
            raise GarmentLibraryError(
                "Falta el archivo GLB solicitado en la biblioteca local."
            )
        return item, file_path


def find_cached_garment(
    body_id: str,
    source_id: str,
    garment_type: str,
) -> tuple[dict[str, str], Path] | None:
    with _store_lock:
        item = next(
            (
                entry
                for entry in _read_items(body_id)
                if entry.get("source_sha256") == source_id
                and entry.get("garment_type") == garment_type
            ),
            None,
        )
        if item is None:
            return None
        file_path = _artifact_path(body_id, item["id"])
        if not file_path.is_file():
            raise GarmentLibraryError(
                "La prenda existe en el índice, pero falta su archivo GLB."
            )
        return item, file_path


def _write_json_atomic(path: Path, payload: dict[str, object]) -> None:
    temporary_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def save_garment(
    body_id: str,
    source_id: str,
    source_filename: str,
    garment_type: str,
    glb: bytes,
    pipeline_info: str,
    base_id: str | None = None,
) -> tuple[dict[str, str], Path]:
    if len(glb) < 12 or glb[:4] != b"glTF":
        raise GarmentLibraryError("No se guardó una malla GLB válida.")

    source_name = PureWindowsPath(source_filename).name
    source_stem = re.sub(
        r"[\x00-\x1f\x7f/\\]",
        "_",
        Path(source_name).stem,
    ).strip(" .")[:120] or "Prenda"
    item_id = uuid.uuid4().hex
    directory = _body_directory(body_id)
    directory.mkdir(parents=True, exist_ok=True)
    file_path = _artifact_path(body_id, item_id)
    temporary_path = file_path.with_name(f".{item_id}.tmp")
    try:
        temporary_path.write_bytes(glb)
        os.replace(temporary_path, file_path)
    finally:
        temporary_path.unlink(missing_ok=True)

    item = {
        "id": item_id,
        "name": source_stem,
        "source_filename": source_name,
        "download_filename": f"{source_stem}_adaptada.glb",
        "garment_type": garment_type,
        "source_sha256": source_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pipeline_info": pipeline_info,
    }
    if base_id:  # made from another item (its photo version): deleting it deletes that one too
        item["base_id"] = base_id

    with _store_lock:
        items = _read_items(body_id)
        _write_json_atomic(
            directory / "manifest.json",
            {"version": 1, "items": [*items, item]},
        )
    return item, file_path



def _base_of(items: list[dict], item: dict) -> dict | None:
    """The item a photo version was made from (older items do not record it)."""
    if item.get("base_id"):
        return next((entry for entry in items if entry["id"] == item["base_id"]), None)
    if not item["source_filename"].endswith("_foto.glb"):
        return None
    # The latest garment with that name, type and data saved before it.
    name = item["source_filename"][: -len("_foto.glb")] + ".glb"
    earlier = [
        entry for entry in items
        if entry["source_filename"] == name
        and entry["garment_type"] == item["garment_type"]
        and entry["pipeline_info"] == item["pipeline_info"]
        and entry.get("created_at", "") <= item.get("created_at", "")
    ]
    return max(earlier, key=lambda entry: entry.get("created_at", ""), default=None)


def delete_garment(body_id: str, item_id: str) -> list[str]:
    """Remove a garment and what it was made from, so making it again starts from zero.

    Its photo version, the simulated garment under it and their source meshes go,
    and with them the cache entries that would have been reused. Returns the ids removed.
    """
    if not _ITEM_ID_PATTERN.fullmatch(item_id):
        raise GarmentLibraryError("El identificador de prenda no es válido.")
    with _store_lock:
        items = _read_items(body_id)
        item = next((entry for entry in items if entry["id"] == item_id), None)
        if item is None:
            return []
        doomed = {item_id}
        base = _base_of(items, item)
        if base is not None:
            doomed.add(base["id"])
        # Photo versions of a removed garment would be reused too: they go as well.
        bases = {entry["id"]: (_base_of(items, entry) or {}).get("id") for entry in items}
        doomed |= {other for other, made_from in bases.items() if made_from in doomed}
        _write_json_atomic(
            _body_directory(body_id) / "manifest.json",
            {"version": 1, "items": [entry for entry in items if entry["id"] not in doomed]},
        )
        for removed in doomed:
            _artifact_path(body_id, removed).unlink(missing_ok=True)
            for source in _body_directory(body_id).glob(f"{removed}.source.*"):
                source.unlink(missing_ok=True)
        return sorted(doomed)

def _processing_lock(key: str) -> threading.Lock:
    with _store_lock:
        return _processing_locks.setdefault(key, threading.Lock())


def process_or_reuse_garment(
    body_mesh: trimesh.Trimesh,
    body_landmarks: dict[str, np.ndarray],
    mesh_contents: bytes,
    filename: str,
    garment_type: str,
    fit: str = "regular",
    edits: dict[str, dict[str, float]] | None = None,
) -> GarmentLibraryResult:
    body_id = body_fingerprint(body_mesh, body_landmarks)
    # The same mesh with another fit is a different garment (cached apart).
    variant = mesh_contents if fit == "regular" else mesh_contents + b"|fit=" + fit.encode()
    if edits:
        variant += b"|edits=" + json.dumps(edits, sort_keys=True).encode()
    if garment_type != "shoes":
        variant += b"|sewn-v5"  # garments saved by the older method are redone
    source_id = source_fingerprint(variant)
    lock_key = f"{body_id}:{garment_type}:{source_id}"

    with _processing_lock(lock_key):
        cached = find_cached_garment(body_id, source_id, garment_type)
        if cached is not None:
            item, file_path = cached
            _keep_source(body_id, item["id"], filename, mesh_contents)
            return GarmentLibraryResult(
                item=item,
                file_path=file_path,
                pipeline_info=item["pipeline_info"],
                cached=True,
            )

        sewn = None
        sewing_failure = ""
        sewn_fit = fit
        if garment_type != "shoes" and body_landmarks:
            # A top that blows up with one fit (a longer body, say) often sews with another.
            attempts = (fit, *(o for o in ("loose", "tight") if o != fit)) if garment_type in UPPER_GARMENT_TYPES else (fit,)
            for sewn_fit in attempts:
                try:
                    if garment_type in UPPER_GARMENT_TYPES:
                        sewn = sew_shirt_on_body(
                            mesh_contents, filename, body_mesh, body_landmarks, sewn_fit, edits
                        )
                    else:
                        sewn = sew_lower_on_body(
                            mesh_contents, filename, body_mesh, body_landmarks, garment_type, sewn_fit, edits
                        )
                    sewing_failure = ""
                    break
                except (SegmentationError, SewingError) as error:
                    sewing_failure = str(error)
                    logger.warning("No se pudo coser por piezas con ajuste %s (%s).", sewn_fit, error)
            if sewn is None and sewing_failure:
                logger.warning("Se usa el ajuste directo.")
        if sewn is None:
            build = load_garment_mesh(
                mesh_contents,
                filename,
                body_mesh,
                garment_type,
                body_landmarks=body_landmarks,
                fit=fit,
                edits=edits,
            )
        if sewn is not None:
            glb, metrics, penetration_pairs = sewn
            build = GarmentBuildResult(scene=None, metrics=metrics, warnings=())
            build.metrics["simulation"] = "blender_sewn"
            build.metrics["fit"] = sewn_fit
            build.metrics["penetration_check"] = "triangle_surface_intersections"
        elif garment_type == "shoes":
            # Los zapatos son rígidos: ya quedaron ajustados a los huesos del pie.
            glb = bytes(build.scene.export(file_type="glb"))
            penetration_pairs = 0
            build.metrics["penetration_check"] = "not_applicable_rigid"
        else:
            glb, _, penetration_pairs = simulate_static_garment(
                body_mesh,
                build.scene,
                garment_type,
                body_landmarks=body_landmarks,
            )
            build.metrics["simulation"] = "blender_completed"
            build.metrics["penetration_check"] = "triangle_surface_intersections"
        build.metrics["penetration_triangle_pairs"] = penetration_pairs
        warnings = build.warnings
        if sewing_failure:
            build.metrics["sewing_failure"] = sewing_failure
            warnings += (f"No se pudo coser por piezas: {sewing_failure} Se usó el ajuste directo.",)
        if penetration_pairs:
            warnings += (
                "La comprobación BVH encontró "
                f"{penetration_pairs} pares de triángulos intersectados; revisa el resultado.",
            )
        pipeline_info = json.dumps(
            {"metrics": build.metrics, "warnings": warnings},
            ensure_ascii=True,
            separators=(",", ":"),
        )
        source_name = filename
        if edits:
            # Told apart from the unmodified garment in the wardrobe.
            stem, dot, suffix = filename.rpartition(".")
            filename = f"{stem}_modificada{dot}{suffix}" if dot else f"{filename}_modificada"
        item, file_path = save_garment(
            body_id,
            source_id,
            filename,
            garment_type,
            glb,
            pipeline_info,
        )
        _keep_source(body_id, item["id"], source_name, mesh_contents)
        return GarmentLibraryResult(
            item=item,
            file_path=file_path,
            pipeline_info=pipeline_info,
            cached=False,
        )


def texture_garment(
    body_id: str,
    item_id: str,
    front: bytes,
    back: bytes,
) -> tuple[dict[str, str], list]:
    """A copy of a saved garment wearing its photos; also the two cut previews."""
    found = get_garment(body_id, item_id)
    source = _source_path(body_id, item_id)
    if found is None or source is None or found[0]["garment_type"] == "shoes":
        raise PhotoError("Esa prenda no admite fotos. Vuelve a subir su malla y simúlala.")
    item, file_path = found
    jacket = item["garment_type"] in ("jacket", "blazer")  # a blazer: a jacket with lapels
    upper = item["garment_type"] in UPPER_GARMENT_TYPES or jacket
    fitted = read_garment_scene(file_path.read_bytes(), file_path.name)[0]

    def sources():  # the mesh as uploaded, or refined as sewing / direct fit do
        for edge in (0.03, None, 0.014):
            scene = read_garment_scene(source.read_bytes(), source.name)[0]
            if edge:
                _densify_scene(scene, edge)
            yield scene

    # Made from photos: no collar piece, so pin it to the neckline and line the inside.
    # (A jacket is a long-sleeve cut open at its zipper: lined, and cut at the zipper.)
    def jacket_pieces(mesh):  # open: two halves at the zipper; zipped: a shirt's pieces
        try:
            return segment_jacket(mesh)
        except SegmentationError:
            return segment(mesh)

    made_here = upper and item["source_filename"].startswith("creada_")
    skirt = item["garment_type"] == "skirt"
    glb, previews = photo_garment(
        sources(), fitted,
        jacket_pieces if jacket else segment if upper else segment_skirt if skirt else segment_lower,
        front, back, PIECE_COLORS, made_here and not jacket, made_here, jacket, item["garment_type"] == "blazer",
    )

    photo_id = source_fingerprint(
        item["source_sha256"].encode() + source_fingerprint(front).encode() + back + b"|photo-v8"
    )
    with _processing_lock(f"{body_id}:{item['garment_type']}:{photo_id}"):
        cached = find_cached_garment(body_id, photo_id, item["garment_type"])
        if cached is not None:
            return cached[0], previews
        stem = Path(item["source_filename"]).stem
        saved, _ = save_garment(
            body_id, photo_id, f"{stem}_foto.glb", item["garment_type"], glb, item["pipeline_info"],
            item["id"],
        )
    return saved, previews
