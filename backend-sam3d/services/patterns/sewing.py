"""Mount a shirt by sewing its cut pieces on the avatar (cloth simulation).

- rest shape: the pieces as designed, resized to the avatar's girth (plus the
  ease of the chosen fit) and with the user's per-piece changes;
- start: the pieces placed around the body with the arms lifted, almost
  undeformed;
- Blender pulls the seams together (sewing springs) and lets the cloth hang by
  gravity and body contact. Nothing is pinned, so the shoulders rest naturally.

The result keeps the uploaded vertex order, so UVs and materials survive.
"""
from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from services.body_skeleton import (
    PART_ARM,
    _attached_to_elbows,
    label_body_vertices,
    without_arms,
)
from services.body_volume import BodyVolume
from services.patterns.analyzer import GarmentMesh, boundary_edges
from services.patterns.editor import apply_edits
from services.patterns.fitting import ARM_EASE, TORSO_EASE, _ellipse_perimeter
from services.patterns.segmenter import Segmentation
from services.sleeve_fit import _ArmChain, _rotate_between

logger = logging.getLogger(__name__)

SCRIPT = Path(__file__).resolve().parents[2] / "simulation" / "scripts" / "sew_garment.py"
PIECE_SPREAD = 0.012  # metres each piece starts away from its neighbours
# Radians the arms are lifted while sewing, in the order they are tried. How
# well the armpit closes depends on it and on the body; 0.25 wins most often.
ARM_OPEN_ANGLES = (0.25, 0.45, 0.85)
SIMULATION_LIMIT = 9000  # piece vertices above which a light copy is simulated
SIMULATION_TARGET = 5000
MAX_SEAM_GAP = 0.05  # metres; 5 % of the stitches may stay wider than this
GOOD_SEAM_GAP = 0.035  # below this no other arm angle is tried
SHOULDER_BAND = 0.03  # share of the body's height held below the top of the shoulders
SHOULDER_REACH = 0.55  # held out to this share of the half shoulder width, from the neck
LAYER_GAP = 0.02  # metres of cloth between skin and an outer garment that count as one solid
STITCH_REACH = 0.012  # share of the garment height: slits narrower than this are sewn


def _perimeter(points: np.ndarray) -> float:
    x = np.percentile(points[:, 0], [2, 98])
    z = np.percentile(points[:, 2], [2, 98])
    return _ellipse_perimeter((x[1] - x[0]) / 2, (z[1] - z[0]) / 2)


def _vertices_of(mesh: GarmentMesh, segmentation: Segmentation, prefix) -> np.ndarray:
    wanted = [i for i, name in enumerate(segmentation.pieces) if name.startswith(prefix)]
    if not wanted:
        return np.zeros(0, dtype=int)
    return np.unique(mesh.faces[np.isin(segmentation.labels, wanted)])


def _sleeve_frame(rest, mesh: GarmentMesh, sleeve: np.ndarray, torso: np.ndarray):
    """(distance along the sleeve from its armhole, offset from its axis, length), or None."""
    shared = np.isin(mesh.weld[sleeve], mesh.weld[torso])
    if not shared.any():
        return None
    start = rest[sleeve[shared]].mean(0)
    far = np.linalg.norm(rest[sleeve] - start, axis=1)
    end = rest[sleeve[far >= np.quantile(far, 0.92)]].mean(0)
    axis = (end - start) / np.linalg.norm(end - start)
    along = (rest[sleeve] - start) @ axis
    return along, rest[sleeve] - start - np.outer(along, axis), float(along.max())


def _ramp(x, rise, full, fall, gone):
    """0 below `rise`, 1 from `full` to `fall`, 0 again from `gone`, smooth in between."""
    return _smoothstep((x - rise) / (full - rise)) * _smoothstep((gone - x) / (gone - fall))


def add_volume(rest: np.ndarray, mesh: GarmentMesh, segmentation: Segmentation, volume: dict) -> np.ndarray:
    """Cut the pieces roomier, so the sewing drapes the extra cloth (a bomber).

    `volume`: "torso" and "sleeve" are extra girth shares at their fullest; the
    hem band and the armholes keep their size. "cuff" scales the girth at the
    cuff (below 1: a rib that holds the wrist).
    """
    rest = rest.copy()
    torso = _vertices_of(mesh, segmentation, ("front", "back"))
    low, high = rest[torso, 1].min(), rest[torso, 1].max()
    share = (rest[torso, 1] - low) / (high - low)
    # Below the armpits only: the armhole keeps its size and meets the sleeve.
    scale = 1.0 + volume.get("torso", 0.0) * _ramp(share, 0.03, 0.22, 0.38, 0.56)
    middle = rest[torso].mean(0)
    for axis in (0, 2):
        rest[torso, axis] = middle[axis] + (rest[torso, axis] - middle[axis]) * scale
    for side in ("left", "right"):
        sleeve = _vertices_of(mesh, segmentation, (f"sleeve_{side}",))
        found = _sleeve_frame(rest, mesh, sleeve, torso) if len(sleeve) else None
        if found is None:
            continue
        along, radial, length = found
        t = along / max(length, 1e-9)
        grow = volume.get("sleeve", 0.0) * _ramp(t, 0.05, 0.3, 0.6, 0.85)
        cuff = (volume.get("cuff", 1.0) - 1.0) * _smoothstep((t - 0.82) / 0.15)
        rest[sleeve] += radial * (grow + cuff)[:, None]
    return rest


def rest_shape(
    mesh: GarmentMesh,
    segmentation: Segmentation,
    scale_y: float,
    body_vertices: np.ndarray,
    landmarks: dict[str, np.ndarray],
    fit: str,
) -> np.ndarray:
    """The designed pieces at the size this avatar needs (metres)."""
    center = (mesh.vertices.min(0) + mesh.vertices.max(0)) / 2
    rest = (mesh.vertices - center) * scale_y
    height = float(np.ptp(body_vertices[:, 1]))
    torso = _vertices_of(mesh, segmentation, ("front", "back"))

    # Torso: widen or narrow so the girth is the avatar's plus the ease.
    body, _ = without_arms(body_vertices, landmarks, height)
    body = body[np.abs(body[:, 0]) < 0.2 * height]
    shoulder = (landmarks["left-shoulder"][1] + landmarks["right-shoulder"][1]) / 2
    hip = (landmarks["left-hip"][1] + landmarks["right-hip"][1]) / 2
    low, high = rest[torso, 1].min(), rest[torso, 1].max()
    # Where each zone falls on the shirt, as a share of its height (hem = 0).
    zones = ((0.12, hip + 0.02 * height), (0.38, hip + 0.35 * (shoulder - hip)),
             (0.66, shoulder - 0.09 * height))
    levels, factors = [], []
    for share, body_y in zones:
        cloth_y = low + share * (high - low)
        cloth = rest[torso[np.abs(rest[torso, 1] - cloth_y) < 0.06 * (high - low)]]
        slab = body[np.abs(body[:, 1] - body_y) < 0.02 * height]
        if len(cloth) >= 12 and len(slab) >= 20:
            levels.append(cloth_y)
            factors.append((_perimeter(slab) + TORSO_EASE[fit]) / _perimeter(cloth))
    if factors:
        # A T-shirt hangs fairly straight: never much narrower than its widest zone.
        factors = np.clip(np.maximum(factors, 0.9 * max(factors)), 0.6, 1.8)
        body_part = _vertices_of(mesh, segmentation, ("front", "back", "collar"))
        scale = np.interp(rest[body_part, 1], levels, factors)
        middle = rest[torso].mean(0)
        # The neckline keeps its size.
        fade = np.clip((high - rest[body_part, 1]) / (0.2 * (high - low)), 0.0, 1.0)
        scale = 1.0 + fade * (scale - 1.0)
        for axis in (0, 2):
            rest[body_part, axis] = middle[axis] + (rest[body_part, axis] - middle[axis]) * scale

    # Sleeves: girth of the upper arm plus ease, measured around each sleeve axis.
    labels = label_body_vertices(body_vertices, landmarks, height)
    arms = body_vertices[labels == PART_ARM] if labels is not None else np.empty((0, 3))
    for side, sign in (("left", 1), ("right", -1)):
        sleeve = _vertices_of(mesh, segmentation, (f"sleeve_{side}",))
        if not len(sleeve) or not len(arms):
            continue
        found = _sleeve_frame(rest, mesh, sleeve, torso)
        if found is None:
            continue
        along, radial, length = found
        ring = (along > 0.55 * length) & (along < 0.85 * length)
        shoulder_point, elbow = landmarks[f"{side}-shoulder"], landmarks[f"{side}-elbow"]
        bone = (elbow - shoulder_point) / np.linalg.norm(elbow - shoulder_point)
        reach = float(np.linalg.norm(elbow - shoulder_point))
        arm = arms[arms[:, 0] * sign > 0]
        t = (arm - shoulder_point) @ bone
        off = np.linalg.norm(arm - shoulder_point - np.outer(t, bone), axis=1)
        upper = off[(t > 0.35 * reach) & (t < 0.65 * reach) & (off < 0.1 * height)]
        if ring.sum() < 8 or len(upper) < 8:
            continue
        factor = (2 * np.pi * np.median(upper) + ARM_EASE[fit]) / (
            2 * np.pi * np.median(np.linalg.norm(radial[ring], axis=1))
        )
        factor = float(np.clip(factor, 0.6, 1.6))
        grow = np.clip(along / (0.3 * length), 0.0, 1.0)  # the armhole stays as cut
        rest[sleeve] += radial * (grow * (factor - 1.0))[:, None]
    return rest


def split_pieces(mesh: GarmentMesh, segmentation: Segmentation):
    """Separate the pieces: (faces, welded id of every new vertex, piece of it, seams)."""
    welded = mesh.welded_faces
    faces, source, piece_of, offset = [], [], [], 0
    for index in range(len(segmentation.pieces)):
        ids, local = np.unique(welded[segmentation.labels == index], return_inverse=True)
        faces.append(local.reshape(-1, 3) + offset)
        source.append(ids)
        piece_of.append(np.full(len(ids), index))
        offset += len(ids)
    faces = np.concatenate(faces)
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2])
                  & (faces[:, 0] != faces[:, 2])]
    source = np.concatenate(source)
    order = np.argsort(source, kind="stable")
    # Chain the copies of each seam vertex: one sewing spring per extra piece.
    same = source[order][1:] == source[order][:-1]
    sew = np.stack([order[:-1][same], order[1:][same]], axis=1)
    piece_of = np.concatenate(piece_of)

    # Some collars are modelled with a slit between them and the neckline: stitch
    # the collar's open edges that almost touch another piece. (Not elsewhere:
    # a cuff resting near the side of the torso must stay free.)
    points = mesh.welded_vertices
    open_edge = np.zeros(len(points), dtype=bool)
    open_edge[boundary_edges(welded).ravel()] = True
    loose = np.flatnonzero(open_edge[source])
    collar = segmentation.pieces.index("collar") if "collar" in segmentation.pieces else -1
    if len(loose) and collar >= 0:
        reach = STITCH_REACH * float(np.ptp(points[:, 1]))
        tree = cKDTree(points[source[loose]])
        pairs = tree.query_pairs(reach, output_type="ndarray")
        a, b = loose[pairs[:, 0]], loose[pairs[:, 1]]
        keep = (piece_of[a] != piece_of[b]) & (source[a] != source[b])
        keep &= (piece_of[a] == collar) | (piece_of[b] == collar)
        sew = np.concatenate([sew, np.stack([a[keep], b[keep]], axis=1)])
    return faces, source, piece_of, sew


def _smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def open_arms(points: np.ndarray, weights: np.ndarray, landmarks, angle: float) -> np.ndarray:
    """Lift the arms away from the torso around the shoulder joints.

    `weights` (0..1) says how much each point follows its arm.
    """
    result = points.copy()
    for side in ("left", "right"):
        pivot = landmarks[f"{side}-shoulder"]
        sign = np.sign(pivot[0] - landmarks["neck"][0]) or 1.0
        rows = np.flatnonzero((weights > 0) & ((points[:, 0] - landmarks["neck"][0]) * sign > 0))
        theta = sign * angle * weights[rows]
        offset = points[rows] - pivot
        result[rows, 0] = pivot[0] + np.cos(theta) * offset[:, 0] - np.sin(theta) * offset[:, 1]
        result[rows, 1] = pivot[1] + np.sin(theta) * offset[:, 0] + np.cos(theta) * offset[:, 1]
    return result


def body_arm_weights(body_mesh: trimesh.Trimesh, landmarks) -> np.ndarray:
    """How much each body vertex follows its arm, blended smoothly at the shoulder."""
    vertices = np.asarray(body_mesh.vertices)
    height = float(np.ptp(vertices[:, 1]))
    labels = label_body_vertices(vertices, landmarks, height)
    if labels is None:
        return np.zeros(len(vertices))
    # Only what the mesh joins to the elbow: hip skin next to a resting hand is
    # labelled as arm too, and lifting it would tear the body in two sheets.
    arm = _attached_to_elbows(vertices, np.asarray(body_mesh.faces), labels == PART_ARM, landmarks)
    weights = arm.astype(float)
    edges = np.asarray(body_mesh.edges_unique)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=len(vertices)), 1)
    for _ in range(12):
        total = np.zeros(len(vertices))
        np.add.at(total, edges[:, 0], weights[edges[:, 1]])
        np.add.at(total, edges[:, 1], weights[edges[:, 0]])
        weights = 0.5 * weights + 0.5 * total / degree
    # Hands and forearms follow completely.
    for side in ("left", "right"):
        elbow = landmarks[f"{side}-elbow"]
        sign = np.sign(elbow[0] - landmarks["neck"][0]) or 1.0
        low = (vertices[:, 1] < elbow[1]) & arm & (vertices[:, 0] * sign > 0)
        weights[low] = 1.0
    return weights


def without_hands(body_mesh: trimesh.Trimesh, landmarks) -> np.ndarray:
    """Body faces for a shirt to collide with: all but the hands.

    A shirt never rests on them, and as the arms come down they catch the hem
    and drag it into folds.
    """
    vertices, faces = np.asarray(body_mesh.vertices), np.asarray(body_mesh.faces)
    height = float(np.ptp(vertices[:, 1]))
    labels = label_body_vertices(vertices, landmarks, height)
    if labels is None:
        return faces
    arm = _attached_to_elbows(vertices, faces, labels == PART_ARM, landmarks)
    hand = np.zeros(len(vertices), dtype=bool)
    for side in ("left", "right"):
        elbow, wrist = landmarks[f"{side}-elbow"], landmarks[f"{side}-wrist"]
        beyond = (vertices - wrist) @ (wrist - elbow) > 0
        hand |= beyond & (np.linalg.norm(vertices - wrist, axis=1) < 0.13 * height)
    return faces[~(hand & arm)[faces].any(axis=1)]


def _welded_mean(values: np.ndarray, weld: np.ndarray) -> np.ndarray:
    total = np.zeros((int(weld.max()) + 1, 3))
    np.add.at(total, weld, values)
    return total / np.bincount(weld, minlength=len(total))[:, None]


def place_pieces(
    mesh: GarmentMesh,
    segmentation: Segmentation,
    rest: np.ndarray,
    body_vertices: np.ndarray,
    landmarks: dict[str, np.ndarray],
    angle: float,
) -> np.ndarray:
    """Put the cut pieces around the body (arms open), without deforming them much.

    Torso pieces keep their shape and follow the lean of the body; each sleeve is
    threaded onto its arm, following shoulder -> elbow -> wrist.
    """
    start = rest.copy()
    height = float(np.ptp(body_vertices[:, 1]))
    body, _ = without_arms(body_vertices, landmarks, height)
    body = body[np.abs(body[:, 0]) < 0.2 * height]
    torso = _vertices_of(mesh, segmentation, ("front", "back"))
    upper = _vertices_of(mesh, segmentation, ("front", "back", "collar"))
    shoulder = (landmarks["left-shoulder"][1] + landmarks["right-shoulder"][1]) / 2

    # Height: the top of the shirt at the base of the neck. Depth: body centre per level.
    start[upper, 1] += shoulder + 0.045 * height - rest[upper, 1].max()
    start[upper, 0] += landmarks["neck"][0] - rest[torso, 0].mean()
    levels = np.linspace(start[torso, 1].min(), shoulder, 16)
    body_z, cloth_z = [], []
    for level in levels:
        slab = body[np.abs(body[:, 1] - level) < 0.025 * height]
        cloth = start[torso[np.abs(start[torso, 1] - level) < 0.04 * height]]
        body_z.append((slab[:, 2].min() + slab[:, 2].max()) / 2 if len(slab) > 10 else np.nan)
        cloth_z.append((cloth[:, 2].min() + cloth[:, 2].max()) / 2 if len(cloth) > 5 else np.nan)
    shift = np.array(body_z) - np.array(cloth_z)
    known = np.isfinite(shift)
    start[upper, 2] += np.interp(start[upper, 1], levels[known], shift[known])

    torso_welded = np.unique(mesh.weld[torso])
    for side in ("left", "right"):
        sleeve = _vertices_of(mesh, segmentation, (f"sleeve_{side}",))
        if not len(sleeve):
            continue
        shared = np.isin(mesh.weld[sleeve], torso_welded)
        if not shared.any():
            continue
        origin = rest[sleeve[shared]].mean(0)
        far = np.linalg.norm(rest[sleeve] - origin, axis=1)
        axis = rest[sleeve[far >= np.quantile(far, 0.92)]].mean(0) - origin
        axis /= np.linalg.norm(axis)
        bones = np.array([landmarks[f"{side}-{name}"] for name in ("shoulder", "elbow", "wrist")])
        sign = np.sign(bones[0, 0] - landmarks["neck"][0]) or 1.0
        theta = sign * angle
        turn = np.array([[np.cos(theta), -np.sin(theta), 0.0], [np.sin(theta), np.cos(theta), 0.0], [0, 0, 1.0]])
        bones = bones[0] + (bones - bones[0]) @ turn.T
        chain = _ArmChain(*bones)
        along = (rest[sleeve] - origin) @ axis
        offset = rest[sleeve] - origin - np.outer(along, axis)
        # Start a little outside the joint, so the cap sits over the deltoid.
        arc = along + 0.02 * height
        tau = np.clip(arc / chain.total, 0.0, 1.0)
        point, tangent = chain.at(tau)
        turned = _rotate_between(offset, np.broadcast_to(axis, tangent.shape), tangent)
        start[sleeve] = point + turned + tangent * (arc - tau * chain.total)[:, None]
    return start


def _smooth(points: np.ndarray, faces: np.ndarray, rounds: int = 3) -> np.ndarray:
    """Taubin smoothing: removes the solver's vertex noise without shrinking."""
    edges = faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=len(points)), 1)[:, None]
    result = points.copy()
    for _ in range(rounds):
        for step in (0.5, -0.53):
            total = np.zeros_like(result)
            np.add.at(total, edges[:, 0], result[edges[:, 1]])
            np.add.at(total, edges[:, 1], result[edges[:, 0]])
            result += step * (total / degree - result)
    return result


def simplify_pieces(rest, start, faces, sew, piece_of, target: int):
    """A lighter copy of the cut pieces for the simulation.

    Vertices of one piece falling in the same cell of a grid (on the rest shape)
    are merged; pieces never merge with each other, so the seams stay separate.
    Returns (rest, start, faces, sew, piece of every vertex).
    """
    triangles = rest[faces]
    area = 0.5 * np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1
    ).sum()
    cell = float(np.sqrt(area / target))
    keys = np.column_stack((piece_of, np.floor(rest / cell).astype(np.int64)))
    cluster = np.unique(keys, axis=0, return_inverse=True)[1].ravel()

    new_faces = cluster[faces]
    new_faces = new_faces[(new_faces[:, 0] != new_faces[:, 1]) & (new_faces[:, 1] != new_faces[:, 2])
                          & (new_faces[:, 0] != new_faces[:, 2])]
    first = np.unique(np.sort(new_faces, axis=1), axis=0, return_index=True)[1]
    new_faces = new_faces[np.sort(first)]
    used, new_faces = np.unique(new_faces, return_inverse=True)
    new_faces = new_faces.reshape(-1, 3)
    index = np.full(int(cluster.max()) + 1, -1)
    index[used] = np.arange(len(used))

    def mean(values):
        total = np.zeros((int(cluster.max()) + 1, 3))
        np.add.at(total, cluster, values)
        return (total / np.maximum(np.bincount(cluster), 1)[:, None])[used]

    pieces = np.zeros(int(cluster.max()) + 1, dtype=int)
    pieces[cluster] = piece_of
    stitches = index[cluster[sew]]
    stitches = stitches[(stitches >= 0).all(axis=1) & (stitches[:, 0] != stitches[:, 1])]
    stitches = np.unique(np.sort(stitches, axis=1), axis=0)
    return mean(rest), mean(start), new_faces, stitches, pieces[used]


def _frames(points: np.ndarray, faces: np.ndarray):
    a, b, c = (points[faces[:, i]] for i in range(3))
    normal = np.cross(b - a, c - a)
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    # The normal axis keeps a fixed length unit so offsets are not stretched.
    normal = normal / np.maximum(length, 1e-12)
    return a, np.stack([b - a, c - a, normal], axis=2), length.ravel()


def transfer(full_rest, full_piece, proxy_rest, proxy_final, proxy_faces, proxy_piece) -> np.ndarray:
    """Carry the simulated motion of the light mesh over to the full one.

    Every full vertex is written in the local frame of the nearest triangles of
    its piece at rest, and rebuilt in the same frames after the simulation.
    """
    result = np.zeros_like(full_rest)
    origin, basis, doubled = _frames(proxy_rest, proxy_faces)
    moved_origin, moved_basis, _ = _frames(proxy_final, proxy_faces)
    edges = proxy_rest[proxy_faces]
    longest = np.max(np.linalg.norm(edges - edges[:, [1, 2, 0]], axis=2), axis=1)
    quality = doubled / np.maximum(longest ** 2, 1e-12)
    face_piece = proxy_piece[proxy_faces[:, 0]]
    centers = edges.mean(axis=1)
    for piece in np.unique(full_piece):
        rows = np.flatnonzero(full_piece == piece)
        candidates = np.flatnonzero((face_piece == piece) & (quality > 0.15))
        if not len(candidates):
            candidates = np.flatnonzero(quality > 0.15)
        count = min(3, len(candidates))
        distance, nearest = cKDTree(centers[candidates]).query(full_rest[rows], k=count)
        distance, nearest = distance.reshape(len(rows), count), nearest.reshape(len(rows), count)
        weight = 1.0 / (distance ** 2 + 1e-8)
        weight /= weight.sum(axis=1, keepdims=True)
        for k in range(count):
            face = candidates[nearest[:, k]]
            local = np.linalg.solve(basis[face], (full_rest[rows] - origin[face])[:, :, None])
            rebuilt = moved_origin[face] + (moved_basis[face] @ local)[:, :, 0]
            result[rows] += weight[:, k, None] * rebuilt
    return result


class SewingError(ValueError):
    """The simulation ran but the shirt did not end up worn."""


def _run_blender(blender: str, timeout_seconds, **arrays) -> tuple[np.ndarray, str]:
    with tempfile.TemporaryDirectory(prefix="ondressme-sew-") as work:
        given, result = Path(work) / "pieces.npz", Path(work) / "sewn.npz"
        np.savez(given, **arrays)
        completed = subprocess.run(
            [blender, "--background", "--factory-startup", "--python-exit-code", "1",
             "--python", str(SCRIPT), "--", "--input", str(given), "--output", str(result)],
            capture_output=True, text=True, timeout=timeout_seconds, check=False,
        )
        if completed.returncode != 0 or not result.is_file():
            raise RuntimeError(
                f"Blender no pudo coser la prenda (código {completed.returncode}). " + (completed.stdout + completed.stderr)[-2500:]
            )
        return np.load(result)["final"], completed.stdout


def sew_on_body(
    blender: str,
    mesh: GarmentMesh,
    segmentation: Segmentation,
    body_mesh: trimesh.Trimesh,
    landmarks: dict[str, np.ndarray],
    scale_y: float,
    fit: str = "regular",
    edits: dict | None = None,
    timeout_seconds: int | None = None,
    layer: tuple[np.ndarray, np.ndarray] | None = None,
    hold_shoulders: bool = False,
    bending: float | None = None,
    angles: tuple[float, ...] = ARM_OPEN_ANGLES,
    volume: dict | None = None,
) -> tuple[np.ndarray, dict]:
    """Return final positions for `mesh.vertices` and a report.

    `layer` is (vertices, faces) of a garment already worn: this one is sewn
    over it (sized to the body plus that layer, and colliding with both).
    `hold_shoulders` keeps the shoulder seam where it is placed: an open jacket
    has no neck ring to hang from and slides off the back otherwise.
    """
    body_vertices = np.asarray(body_mesh.vertices, dtype=np.float64)
    layer_vertices = None if layer is None else np.asarray(layer[0], dtype=np.float64)
    solid = body_vertices if layer is None else np.vstack([body_vertices, layer_vertices])
    rest = rest_shape(mesh, segmentation, scale_y, solid, landmarks, fit)
    if edits:
        rest = apply_edits(rest, mesh.faces, mesh.weld, segmentation, edits)
    if volume:
        rest = add_volume(rest, mesh, segmentation, volume)

    cut_faces, full_source, full_piece, cut_sew = split_pieces(mesh, segmentation)
    full_rest = _welded_mean(rest, mesh.weld)[full_source]
    # Sew with the arms open (no cloth trapped against the ribs), then close them.
    arm_weight = body_arm_weights(body_mesh, landmarks)
    collision_faces = without_hands(body_mesh, landmarks)
    simplified = len(full_source) > SIMULATION_LIMIT
    shoulder = (landmarks["left-shoulder"][1] + landmarks["right-shoulder"][1]) / 2
    height = float(np.ptp(body_vertices[:, 1]))

    best, held_once = None, False
    for attempt, angle in enumerate(angles):
        body_open = open_arms(body_vertices, arm_weight, landmarks, angle)
        placed = place_pieces(mesh, segmentation, rest, solid, landmarks, angle)
        collide_closed, collide_open, collide_faces = body_vertices, body_open, collision_faces
        if layer is not None:
            # The worn garment opens its sleeves with the arms they are on.
            carried = arm_weight[cKDTree(body_vertices).query(layer_vertices)[1]]
            collide_closed = solid
            collide_open = np.vstack([body_open, open_arms(layer_vertices, carried, landmarks, angle)])
            collide_faces = np.vstack([collision_faces, np.asarray(layer[1]) + len(body_vertices)])
        start = _welded_mean(placed, mesh.weld)[full_source]
        # Seam vertices of a sleeve belong to the sleeve's copy, not to the average.
        for index in range(len(segmentation.pieces)):
            rows = np.flatnonzero(full_piece == index)
            own = np.unique(mesh.faces[segmentation.labels == index])
            total = np.zeros((int(mesh.weld.max()) + 1, 3))
            count = np.zeros(len(total))
            np.add.at(total, mesh.weld[own], placed[own])
            np.add.at(count, mesh.weld[own], 1.0)
            start[rows] = total[full_source[rows]] / count[full_source[rows]][:, None]

        rest_pieces, faces, sew, piece_of = full_rest, cut_faces, cut_sew, full_piece
        if simplified:
            # Dense garments would take hours; simulate a light copy instead.
            rest_pieces, start, faces, sew, piece_of = simplify_pieces(
                full_rest, start, cut_faces, cut_sew, full_piece, SIMULATION_TARGET
            )

        # Pull the pieces a little apart so none starts crossing its neighbour.
        # The last attempt starts them further apart.
        spread = PIECE_SPREAD * (2 if attempt == len(angles) - 1 else 1)
        for index, name in enumerate(segmentation.pieces):
            rows = piece_of == index
            if name in ("front", "front_left", "front_right"):
                start[rows, 2] += spread
            elif name == "back":
                start[rows, 2] -= spread
        reach = LAYER_GAP if layer is not None else None
        volume = BodyVolume(collide_open, collide_faces, close_gaps=layer is not None, closing_radius=reach)
        start, _ = volume.push_out(start, margin=0.006, tolerance=0.0)
        held = {} if bending is None else {"bending": np.array(bending)}
        if hold_shoulders:
            torso = np.isin(piece_of, [i for i, n in enumerate(segmentation.pieces) if n.startswith(("front", "back"))])
            top = start[torso, 1].max()
            # Only beside the neck: the deltoid moves when the arms come down, and
            # cloth held there would be crushed by it.
            reach = SHOULDER_REACH * abs(landmarks["left-shoulder"][0] - landmarks["right-shoulder"][0]) / 2
            centre = landmarks["neck"][0]
            near_neck = np.abs(start[:, 0] - centre) < reach
            held["pins"] = np.flatnonzero(torso & near_neck & (start[:, 1] > top - SHOULDER_BAND * height))
        try:
            final, output = _run_blender(
                blender, timeout_seconds, start=start, rest=rest_pieces, faces=faces, sew=sew,
                body_open=collide_open, body_vertices=collide_closed, body_faces=collide_faces, **held,
            )
        except RuntimeError as error:
            if layer is None or attempt == len(angles) - 1:
                raise
            logger.warning("La simulación falló con los brazos a %s: %s", angle, str(error)[-200:])
            continue  # the solver blew up (layers squeeze cloth): try the next arm angle
        # The solver can let the shirt slip off the shoulders.
        gap = np.linalg.norm(final[sew[:, 0]] - final[sew[:, 1]], axis=1)
        if np.percentile(final[:, 1], 99) > shoulder + 0.5 * height or np.median(gap) > 0.1:
            # The solver blew up: more arm angles would only blow up the same way.
            raise SewingError("La simulación de costura se disparó.")
        slipped = np.percentile(final[:, 1], 99) <= shoulder - 0.02 * height
        logger.info("Costura (brazos a %.2f): top %.3f, hombro %.3f, costuras %.3f", angle,
                    float(np.percentile(final[:, 1], 99)), float(shoulder), float(np.median(gap)))
        if slipped or np.median(gap) >= 0.02:
            continue
        held_once = True
        widest = float(np.percentile(gap, 95))
        if best is None or widest < best[0]:
            best = (widest, final, output, rest_pieces, faces, sew, piece_of, angle)
        if widest <= GOOD_SEAM_GAP:
            break
    if not held_once:
        raise SewingError("La prenda no se sostuvo sobre los hombros al coserla.")
    widest, final, output, rest_pieces, faces, sew, piece_of, angle = best
    if widest > MAX_SEAM_GAP:
        # Typical of models whose parts are not really joined (loose collars).
        raise SewingError("Quedaron costuras abiertas al coser la prenda.")

    report = {"seam_vertex_pairs": int(len(sew))}
    for key in ("SEAM_GAP_MEDIAN", "SEAM_GAP_P95", "PENETRATION_TRIANGLE_PAIRS"):
        match = re.search(rf"{key}=([\d.]+)", output)
        if match:
            report[key.lower()] = float(match.group(1))
    report["arm_angle"] = angle
    if simplified:
        final = transfer(full_rest, full_piece, rest_pieces, final, faces, piece_of)
    report["simulated_vertices"] = int(len(rest_pieces))
    # Close the seams: both sides of a stitch end at the same point.
    welded = np.zeros((int(mesh.weld.max()) + 1, 3))
    np.add.at(welded, full_source, final)
    welded /= np.maximum(np.bincount(full_source, minlength=len(welded)), 1)[:, None]
    welded = _smooth(welded, mesh.welded_faces)
    # Whatever is still inside the avatar is lifted just above its skin.
    volume = BodyVolume(
        collide_closed, body_mesh.faces if layer is None else collide_faces,
        close_gaps=layer is not None, closing_radius=reach,
    )
    welded, lifted = volume.push_out(welded, margin=0.003, tolerance=0.001, max_push=0.03)
    report["vertices_lifted"] = int(lifted)
    return welded[mesh.weld], report
