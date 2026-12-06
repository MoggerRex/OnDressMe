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
    SKIRT,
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
from services.jacket_shape import (
    JACKET_LIFT, close_front, cuff_from_photo, drape, hang_front, hug_neck, jacket_volume, lift_upper, press, puff_from_photo, snug_sleeves,
)
from services.lower_shape import faces_down_to_the_photo_hem, restore_leg_shape
from services.skirt import sew_skirt
from services.patterns.analyzer import boundary_edges, weld_ids
from services.patterns.segmenter import PIECE_NAMES, SegmentationError
from services.patterns.service import PIECE_COLORS
from services.patterns.sewing import SewingError
from services.photo_texture import PhotoError, garment_mask, load_photo

logger = logging.getLogger(__name__)

FITS = ("tight", "regular", "loose")
# A blazer is tailored: the shirt block a little bigger, no extra cloth, fitted first.
BLAZER_BLOCK = {"chest": 53, "length": 70, "hem": 51, "shoulder": 45, "armhole": 24,
                "neck": 14, "sleeve": 62, "cuff": 10, "angle": 35}
BLAZER_VOLUME = {"torso": 0.0, "sleeve": -0.1, "cuff": 0.9}  # sleeves cut a little closer (narrower tears them)
BLAZER_FITS = {"tight": ("tight", "regular")}  # any other: regular first (tight wrinkled more)
JACKET_FITS = {"tight": ("tight", "regular")}  # any other asks for a roomy jacket: loose first
MIN_MATCH = 0.6  # outline overlap below this is not the chosen kind of garment
STRAY = 0.35  # metres a garment may stick out of the body's box
CUT_ROUNDS = 12  # smoothing passes along a blazer's slanted cut
ZIPPER_HALF = 0.045  # metres of the block's front cut away each side of the middle when worn open
LAPEL_HALF = 0.075  # metres a blazer's front is cut away each side of the middle at the neckline
LAPEL_SLIT = 0.012  # metres each side of the middle cut below a blazer's button (its fronts meet there)
LAPEL_BUTTON = 0.5  # share of the front's height, from the top, where its V closes at the button
NAMES = {"jacket": "chaqueta", "blazer": "saco", "tshirt": "camiseta", "tank": "sin_mangas", "longsleeve": "manga_larga",
         "pants": "pantalon", "shorts": "short", "skirt": "falda"}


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


def _open_jacket(body_mesh, body_landmarks, body_id: str, measures: dict, filename: str, fit: str, open_front: bool,
                 kind: str = "jacket"):
    """A long-sleeve shirt, roomier, with the front cut open at the zipper (a blazer: in a V down to the button).

    Sewn like the long-sleeve shirt (that block sits well on the neck and arms),
    then the faces of a strip down the middle of the front are dropped.
    """
    blazer = kind == "blazer"
    block = BLAZER_BLOCK if blazer else STANDARD["jacket"]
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
        if kind == "blazer":  # a slit below the button, widening up to the neckline: the lapels
            top, bottom = centres[front, 1].max(), centres[front, 1].min()
            button = top - LAPEL_BUTTON * (top - bottom)
            rise = np.clip((centres[:, 1] - button) / (top - button), 0, 1)
            reach = LAPEL_SLIT + (LAPEL_HALF - LAPEL_SLIT) * rise
            kept = ~(front & (np.abs(centres[:, 0] - middle) < reach))
    flat = vertices
    if blazer and open_front:
        # The pattern's edge (what the photo is cut by) put on the lapels' line exactly.
        weld, edges, degree = _cut_edge(vertices, faces, kept)
        on = (degree == 2)[weld]
        rise = np.clip((vertices[on, 1] - button) / (top - button), 0, 1)
        flat = vertices.copy()
        flat[on, 0] = middle + np.sign(vertices[on, 0] - middle) * (LAPEL_SLIT + (LAPEL_HALF - LAPEL_SLIT) * rise)
    used, cut_faces = np.unique(faces[kept], return_inverse=True)
    cut_faces = cut_faces.reshape(-1, 3)
    source = export_glb(flat[used], cut_faces, uv[used])
    # Cut roomy from the start: the sewing drapes and folds the extra cloth.
    volume = BLAZER_VOLUME if blazer else jacket_volume(measures.get("puff", 0) / 100, measures.get("cuff_ratio", 100) / 100)
    source_id = source_fingerprint(source + json.dumps([fit, bool(open_front), volume, JACKET_LIFT, "jacket-v11", kind]).encode())
    cached = _cached(body_id, source_id, kind)
    if cached is not None:
        return cached
    lengths = length_edits("jacket", measures)
    edits = {"front": lengths["front_left"], "back": lengths["back"]} if lengths else None

    failure = ""
    for attempt in (BLAZER_FITS if blazer else JACKET_FITS).get(fit, ("regular", "loose") if blazer else ("loose", "regular")):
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
    lapels = None
    if blazer and open_front:
        weld, _, degree = _cut_edge(vertices, faces, kept)
        lapels = degree > 0
    if open_front:
        final = hug_neck(final, vertices, faces, body_mesh, body_landmarks, lapels)
    final = lift_upper(final, body_mesh, body_landmarks)
    if blazer and open_front:  # buttoned below the lapels, and falling straight like tailored wool
        final = close_front(final, vertices, lapels[weld], middle, button, float(body_landmarks["neck"][0]))
        final = drape(final, vertices, body_landmarks, middle)
        final = snug_sleeves(final, vertices, body_mesh, body_landmarks, middle)
    elif open_front:
        final = hang_front(final, body_landmarks)
    if blazer:  # ironed wool, and the slanted cut (it follows the triangles) straightened
        final = press(final, vertices, faces, body_mesh)
        final = _smooth_cut(final, vertices, faces, kept)
    metrics.update(simulation="blender_sewn", penetration_triangle_pairs=pairs, fit=attempt, open_front=bool(open_front))
    return _save_built(body_id, filename, kind, source, source_id, final[used], cut_faces, uv[used], metrics)


def _cut_edge(source: np.ndarray, faces: np.ndarray, kept: np.ndarray):
    """(weld ids, edges along the cut, how many of them meet at each welded point)."""
    weld = weld_ids(source)
    before = {tuple(e) for e in boundary_edges(weld[faces])}
    edges = np.array([e for e in boundary_edges(weld[faces[kept]]) if tuple(e) not in before], int).reshape(-1, 2)
    return weld, edges, np.bincount(edges.ravel(), minlength=int(weld.max()) + 1)


def _smooth_cut(final: np.ndarray, source: np.ndarray, faces: np.ndarray, kept: np.ndarray, rounds: int = CUT_ROUNDS):
    """The edge of a cut (faces not `kept`) evened out: each point of it moves towards its two neighbours."""
    weld, edges, degree = _cut_edge(source, faces, kept)
    if not len(edges):
        return final
    count = int(weld.max()) + 1
    points = np.zeros((count, 3))
    np.add.at(points, weld, final)
    points /= np.bincount(weld, minlength=count)[:, None]
    for _ in range(rounds):
        total = np.zeros((count, 3))
        np.add.at(total, edges[:, 0], points[edges[:, 1]])
        np.add.at(total, edges[:, 1], points[edges[:, 0]])
        inner = degree == 2  # the ends of the cut stay
        points[inner] = 0.5 * points[inner] + 0.25 * total[inner]
    out = final.copy()
    moved = (degree == 2)[weld]
    out[moved] = points[weld[moved]]
    return out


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


def _skirt(body_mesh, body_landmarks, body_id, measures, filename, fit):
    """Hang the skirt from the waist and let it fall (services/skirt.py)."""
    source = _refined(garment_glb(SKIRT, measures))
    source_id = source_fingerprint(source + json.dumps([fit, measures["length"], "skirt-v1"]).encode())
    cached = _cached(body_id, source_id, SKIRT)
    if cached is not None:
        return cached
    flat, faces, uv = _arrays(source)
    try:
        final, report = sew_skirt(flat, faces, body_mesh, body_landmarks, measures, fit)
    except RuntimeError as error:
        logger.warning("No se pudo simular la falda: %s", error)
        raise PhotoError("No se pudo simular la falda en el maniquí. Prueba con otro ajuste.") from error
    metrics = {**report, "simulation": "blender_draped", "fit": fit, "shape": measures["style"]}
    return _save_built(body_id, filename, SKIRT, source, source_id, final, faces, uv, metrics)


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
    kind = "jacket" if garment_type == "blazer" else garment_type  # a blazer is cut as a jacket
    if kind not in GARMENT_TYPES or size not in SIZES or fit not in FITS:
        raise PhotoError("Tipo de prenda, talla o ajuste no válidos.")
    mask = garment_mask(load_photo(front))
    measures, match = measure_from_photo(kind, mask, size)
    if match < MIN_MATCH:
        raise PhotoError(
            "La silueta de la foto no se parece a ese tipo de prenda. Revisa el tipo "
            "elegido y que la prenda esté extendida y entera."
        )
    if kind == "jacket":
        measures["puff"] = int(round(100 * puff_from_photo(mask)))
        measures["cuff_ratio"] = int(round(100 * cuff_from_photo(mask)))
    filename = f"creada_{NAMES[garment_type]}_{size}.glb"
    result = None
    if kind == SKIRT:
        result = _skirt(body_mesh, body_landmarks, body_id, measures, filename, fit)
    elif kind == "jacket":  # a blazer is always worn open
        result = _open_jacket(body_mesh, body_landmarks, body_id, measures, filename, fit,
                              open_front or garment_type == "blazer", garment_type)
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
    pieces = pattern_report(kind, measures)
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
