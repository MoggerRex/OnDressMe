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
from services.jacket_shape import JACKET_LIFT, cuff_from_photo, hang_front, hug_neck, jacket_volume, lift_upper, puff_from_photo
from services.lower_shape import faces_down_to_the_photo_hem, restore_leg_shape
from services.patterns.segmenter import PIECE_NAMES, SegmentationError
from services.patterns.service import PIECE_COLORS
from services.patterns.sewing import SewingError
from services.photo_texture import PhotoError, garment_mask, load_photo

logger = logging.getLogger(__name__)

FITS = ("tight", "regular", "loose")
JACKET_FITS = {"tight": ("tight", "regular")}  # any other asks for a roomy jacket: loose first
MIN_MATCH = 0.6  # outline overlap below this is not the chosen kind of garment
STRAY = 0.35  # metres a garment may stick out of the body's box
ZIPPER_HALF = 0.045  # metres of the block's front cut away each side of the middle when worn open
NAMES = {"jacket": "chaqueta", "tshirt": "camiseta", "tank": "sin_mangas", "longsleeve": "manga_larga",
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


def _open_jacket(body_mesh, body_landmarks, body_id: str, measures: dict, filename: str, fit: str, open_front: bool):
    """A long-sleeve shirt, roomier, with the front cut open at the zipper.

    Sewn like the long-sleeve shirt (that block sits well on the neck and arms),
    then the faces of a strip down the middle of the front are dropped.
    """
    block = STANDARD["jacket"]
    long_glb = garment_glb("longsleeve", block)
    vertices, faces, uv = _arrays(long_glb)
    centres = vertices[faces].mean(1)
    middle = (vertices[:, 0].min() + vertices[:, 0].max()) / 2
    torso = np.abs(centres[:, 0] - middle) < 0.15 * np.ptp(vertices[:, 0])
    ahead = centres[:, 2] > np.median(centres[torso, 2])
    front = torso & ahead
    kept = np.ones(len(faces), bool)
    if open_front:
        # Cut along the pattern's own columns (u in the UVs), so the edge is straight.
        u = uv[faces][..., 0]
        scale = np.ptp(u[front]) / np.ptp(centres[front, 0])
        middle_u, half = (u[front].min() + u[front].max()) / 2, ZIPPER_HALF * scale
        columns = np.unique(np.round(u[front], 6))
        low = columns[columns >= middle_u - half][0]
        high = columns[columns <= middle_u + half][-1]
        kept = ~(front & (u >= low - 1e-6).all(1) & (u <= high + 1e-6).all(1))
    used, cut_faces = np.unique(faces[kept], return_inverse=True)
    cut_faces = cut_faces.reshape(-1, 3)
    source = export_glb(vertices[used], cut_faces, uv[used])
    # Cut roomy from the start: the sewing drapes and folds the extra cloth.
    volume = jacket_volume(measures.get("puff", 0) / 100, measures.get("cuff_ratio", 100) / 100)
    source_id = source_fingerprint(source + json.dumps([fit, bool(open_front), volume, JACKET_LIFT, "jacket-v9"]).encode())
    cached = _cached(body_id, source_id, "jacket")
    if cached is not None:
        return cached
    lengths = length_edits("jacket", measures)
    edits = {"front": lengths["front_left"], "back": lengths["back"]} if lengths else None

    failure = ""
    for attempt in JACKET_FITS.get(fit, ("loose", "regular")):
        try:
            sewn, metrics, pairs = sew_shirt_on_body(
                long_glb, "chaqueta.glb", body_mesh, body_landmarks, attempt, edits, volume
            )
        except (SewingError, SegmentationError) as error:
            failure = str(error)
            logger.warning("La chaqueta no cosió con ajuste %s: %s", attempt, error)
            continue
        final, sewn_faces, _ = _arrays(sewn)
        if np.array_equal(sewn_faces, faces) and not _stray(body_mesh, final[used]):
            break
        failure = "salió disparada"
    else:
        raise PhotoError(f"No se pudo coser la chaqueta ({failure}). Prueba con otro ajuste.")
    if open_front:
        final = hug_neck(final, vertices, faces, body_mesh, body_landmarks)
    final = lift_upper(final, body_mesh, body_landmarks)
    if open_front:
        final = hang_front(final, body_landmarks)
    metrics.update(simulation="blender_sewn", penetration_triangle_pairs=pairs, fit=attempt, open_front=bool(open_front))
    return _save_built(body_id, filename, "jacket", source, source_id, final[used], cut_faces, uv[used], metrics)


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
    open_front: bool = True,
    under_id: str | None = None,
) -> dict:
    """Measure, cut the patterns, sew them on the avatar and put the photos on.

    `open_front` and `under_id` are for jackets: worn open or zipped, and over
    which garment of the wardrobe.
    """
    if garment_type not in GARMENT_TYPES or size not in SIZES or fit not in FITS:
        raise PhotoError("Tipo de prenda, talla o ajuste no válidos.")
    mask = garment_mask(load_photo(front))
    measures, match = measure_from_photo(garment_type, mask, size)
    if match < MIN_MATCH:
        raise PhotoError(
            "La silueta de la foto no se parece a ese tipo de prenda. Revisa el tipo "
            "elegido y que la prenda esté extendida y entera."
        )
    if garment_type == "jacket":
        measures["puff"] = int(round(100 * puff_from_photo(mask)))
        measures["cuff_ratio"] = int(round(100 * cuff_from_photo(mask)))
    filename = f"creada_{NAMES[garment_type]}_{size}.glb"
    result = None
    if garment_type == "jacket":
        result = _open_jacket(body_mesh, body_landmarks, body_id, measures, filename, fit, open_front)
    elif garment_type == "tshirt":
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
