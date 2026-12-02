"""The whole "create a garment from its photos" flow.

Independent from the upload flow: it only builds a mesh and then calls the same
sewing library and photo texturing that uploaded models use.
"""
from __future__ import annotations

import json
import logging

import numpy as np
import trimesh

from services.blender_simulator import _densify_scene, sew_lower_on_body, sew_shirt_on_body
from services.garment_creator import (
    GARMENT_TYPES,
    LABELS,
    LOWER,
    SIZES,
    STANDARD,
    export_glb,
    garment_glb,
    length_edits,
    measure_from_photo,
    mesh_measures,
    pattern_report,
    short_sleeve_faces,
)
from services.garment_pipeline import read_garment_scene
from services.garment_library import (
    GarmentLibraryResult,
    _keep_source,
    find_cached_garment,
    get_garment,
    process_or_reuse_garment,
    save_garment,
    source_fingerprint,
    texture_garment,
)
from services.lower_shape import faces_down_to_the_photo_hem, restore_leg_shape
from services.patterns.segmenter import PIECE_NAMES, SegmentationError
from services.patterns.service import PIECE_COLORS
from services.patterns.sewing import SewingError
from services.photo_texture import PhotoError, garment_mask, load_photo

logger = logging.getLogger(__name__)

FITS = ("tight", "regular", "loose")
MIN_MATCH = 0.6  # outline overlap below this is not the chosen kind of garment
STRAY = 0.35  # metres a garment may stick out of the body's box
NAMES = {"tshirt": "camiseta", "tank": "sin_mangas", "longsleeve": "manga_larga",
         "pants": "pantalon", "shorts": "short"}


def _stray(body_mesh, vertices: np.ndarray) -> bool:
    """The sewing check can pass a garment that the solver threw off the body."""
    low, high = np.asarray(body_mesh.bounds)
    return bool(np.any(vertices.min(0) < low - STRAY) or np.any(vertices.max(0) > high + STRAY))


def _arrays(glb: bytes):
    mesh = trimesh.load(trimesh.util.wrap_as_stream(glb), file_type="glb", force="mesh", process=False)
    return np.asarray(mesh.vertices), np.asarray(mesh.faces), np.asarray(mesh.visual.uv)


def _short_sleeve_top(body_mesh, body_landmarks, body_id: str, measures: dict, filename: str, fit: str):
    """Sew the long-sleeve block, which sits well on the arms, then cut the sleeves.

    A short sleeve sewn on its own rides up and gapes at the armpit.
    """
    block = STANDARD["longsleeve"]
    sleeve = measures["sleeve"] * block["chest"] / measures["chest"]
    edits = length_edits("tshirt", measures)
    long_glb = garment_glb("longsleeve", block)
    vertices, faces, uv = _arrays(long_glb)
    kept = short_sleeve_faces(block, sleeve)
    used, short_faces = np.unique(faces[kept], return_inverse=True)
    short_faces = short_faces.reshape(-1, 3)
    source = export_glb(vertices[used], short_faces, uv[used])
    source_id = source_fingerprint(source + json.dumps([fit, edits, "cut-v1"]).encode())
    cached = _cached(body_id, source_id, "tshirt")
    if cached is not None:
        return cached

    for attempt in (fit, *(other for other in ("loose", "tight") if other != fit)):
        try:
            sewn, metrics, pairs = sew_shirt_on_body(
                long_glb, "manga.glb", body_mesh, body_landmarks, attempt, edits or None
            )
        except (SewingError, SegmentationError) as error:
            logger.warning("La manga no cosió con ajuste %s: %s", attempt, error)
            continue
        final, sewn_faces, _ = _arrays(sewn)
        if np.array_equal(sewn_faces, faces) and not _stray(body_mesh, final[used]):
            break
    else:
        return None
    metrics.update(simulation="blender_sewn", penetration_triangle_pairs=pairs, fit=attempt)
    return _save_built(
        body_id, filename, "tshirt", source, source_id, final[used], short_faces, uv[used], metrics
    )


def _save_built(body_id, filename, kind, source, source_id, final, faces, uv, metrics):
    """Keep a garment finished here in the wardrobe, with its flat mesh for the photos."""
    info = json.dumps({"metrics": metrics, "warnings": []}, separators=(",", ":"))
    item, _ = save_garment(body_id, source_id, filename, kind, export_glb(final, faces, uv), info)
    _keep_source(body_id, item["id"], filename, source)
    return GarmentLibraryResult(item, get_garment(body_id, item["id"])[1], info, False)


def _cached(body_id, source_id, kind):
    found = find_cached_garment(body_id, source_id, kind)
    if found is None:
        return None
    return GarmentLibraryResult(found[0], found[1], found[0]["pipeline_info"], True)


def _refined(glb: bytes) -> bytes:
    """The mesh as the sewing will use it: it subdivides short garments, and the
    shaping afterwards needs both to have the same faces."""
    scene = read_garment_scene(glb, "prenda.glb")[0]
    _densify_scene(scene, 0.03)
    return bytes(scene.export(file_type="glb"))


def _shaped_pants(body_mesh, body_landmarks, body_id, measures, kind, filename, fit):
    """Sew the pants, then give the legs the width and curve seen in the photo."""
    source = _refined(garment_glb(kind, measures))
    source_id = source_fingerprint(source + json.dumps([fit, "shape-v11"]).encode())
    cached = _cached(body_id, source_id, kind)
    if cached is not None:
        return cached
    try:
        sewn, metrics, pairs = sew_lower_on_body(
            source, filename, body_mesh, body_landmarks, kind, fit, None
        )
    except (SewingError, SegmentationError) as error:
        logger.warning("No se pudo coser el pantalón con su forma: %s", error)
        return None
    flat, faces, uv = _arrays(source)
    final, sewn_faces, _ = _arrays(sewn)
    if not np.array_equal(sewn_faces, faces):
        return None
    # Straight and fitted cuts are best as the sewing leaves them: restoring
    # their width only adds ripples.
    if measures["style"] in ("abombado", "holgado", "acampanado"):
        final = restore_leg_shape(final, flat, measures, body_mesh, body_landmarks, kind, faces)
    metrics.update(simulation="blender_sewn", penetration_triangle_pairs=pairs, shape=measures["style"])
    if kind == "shorts":
        kept = faces_down_to_the_photo_hem(final, flat, faces, measures, body_mesh, body_landmarks)
        used, faces = np.unique(faces[kept], return_inverse=True)
        faces = faces.reshape(-1, 3)
        final, uv = final[used], uv[used]
        source = export_glb(flat[used], faces, uv)  # the photos map onto what is left
    return _save_built(body_id, filename, kind, source, source_id, final, faces, uv, metrics)


def create_garment(
    body_mesh,
    body_landmarks,
    body_id: str,
    front: bytes,
    back: bytes,
    garment_type: str,
    size: str = "M",
    fit: str = "regular",
) -> dict:
    """Measure, cut the patterns, sew them on the avatar and put the photos on."""
    if garment_type not in GARMENT_TYPES or size not in SIZES or fit not in FITS:
        raise PhotoError("Tipo de prenda, talla o ajuste no válidos.")
    mask = garment_mask(load_photo(front))
    measures, match = measure_from_photo(garment_type, mask, size)
    if match < MIN_MATCH:
        raise PhotoError(
            "La silueta de la foto no se parece a ese tipo de prenda. Revisa el tipo "
            "elegido y que la prenda esté extendida y entera."
        )
    filename = f"creada_{NAMES[garment_type]}_{size}.glb"
    result = None
    if garment_type == "tshirt":
        result = _short_sleeve_top(body_mesh, body_landmarks, body_id, measures, filename, fit)
    elif garment_type in LOWER and "profile" in measures:
        result = _shaped_pants(
            body_mesh, body_landmarks, body_id, measures, garment_type, filename, fit
        )
    if result is None:  # every other garment (and those that did not sew above)
        shape = measures if garment_type == "tshirt" else mesh_measures(garment_type, measures)
        result = process_or_reuse_garment(
            body_mesh, body_landmarks, garment_glb(garment_type, shape), filename,
            garment_type, fit, length_edits(garment_type, measures) or None,
        )
    if _stray(body_mesh, np.asarray(trimesh.load(result.file_path, force="mesh").vertices)):
        raise PhotoError(
            "La simulación lanzó la prenda fuera del maniquí. Prueba con otro ajuste o talla."
        )
    item, previews = texture_garment(body_id, result.item["id"], front, back)
    pieces = pattern_report(garment_type, measures)
    for piece in pieces:
        piece["name"] = PIECE_NAMES[piece["id"]]
        piece["color"] = PIECE_COLORS[piece["id"]]
    return {
        "item": item,
        "previews": previews,
        "match": round(match, 3),
        "measures": [
            {"name": LABELS[key], "value": value} for key, value in measures.items() if key in LABELS
        ],
        "pieces": pieces,
        "pipeline_info": result.pipeline_info,
    }
