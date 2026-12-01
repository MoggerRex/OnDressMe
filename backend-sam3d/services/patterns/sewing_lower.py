"""Mount pants and shorts by sewing their pieces on the avatar (cloth simulation).

Same idea as the shirt (services/patterns/sewing.py):
- rest shape: the designed pieces at the girth this avatar needs plus the ease of
  the chosen fit, with the user's per-piece changes;
- start: the pieces around hips and legs, with the legs slightly apart;
- Blender sews the seams, brings the legs back and lets the cloth hang.

Differences: the top edge of the waist is held (pants stay up by their
waistband), arms and hands are not part of the collision body, and loose extras
(buttons, belt loops) are not simulated: they follow the cloth under them.
"""
from __future__ import annotations

import re

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from services.body_skeleton import PART_ARM, PART_LEG, body_without_arms, label_body_vertices
from services.body_volume import BodyVolume
from services.leg_fit import body_crotch_y
from services.patterns.analyzer import GarmentMesh, boundary_edges, connected_faces, face_adjacency
from services.patterns.editor import apply_edits
from services.patterns.fitting import _ellipse_perimeter
from services.patterns.segmenter import Segmentation
from services.patterns.sewing import (
    SIMULATION_LIMIT,
    SIMULATION_TARGET,
    SewingError,
    _run_blender,
    _smooth,
    _smoothstep,
    _welded_mean,
    simplify_pieces,
    split_pieces,
    transfer,
)
from services.sleeve_fit import _ArmChain

# Ease in metres of girth.
EASE = {
    "tight": {"waist": 0.000, "hip": 0.020, "leg": 0.020},
    "regular": {"waist": 0.012, "hip": 0.050, "leg": 0.050},
    "loose": {"waist": 0.035, "hip": 0.100, "leg": 0.110},
}
LEG_OPEN_ANGLE = 0.18  # radians each leg is moved out while sewing
PIECE_SPREAD = 0.012
MAX_SEAM_GAP = 0.03  # metres; 5 % of the stitches may stay wider than this


def _perimeter(points: np.ndarray) -> float:
    x = np.percentile(points[:, 0], [2, 98])
    z = np.percentile(points[:, 2], [2, 98])
    return _ellipse_perimeter((x[1] - x[0]) / 2, (z[1] - z[0]) / 2)


def _centre(points: np.ndarray) -> np.ndarray:
    return (points.min(0) + points.max(0)) / 2


def _side_vertices(mesh: GarmentMesh, segmentation: Segmentation, side: str) -> np.ndarray:
    wanted = [i for i, n in enumerate(segmentation.pieces) if n.startswith("pant") and n.endswith(side)]
    return np.unique(mesh.faces[np.isin(segmentation.labels, wanted)])


def garment_crotch(mesh: GarmentMesh, segmentation: Segmentation) -> float:
    """Height where the two legs of the garment meet (mesh coordinates)."""
    left = np.unique(mesh.weld[_side_vertices(mesh, segmentation, "left")])
    right = np.unique(mesh.weld[_side_vertices(mesh, segmentation, "right")])
    shared = np.intersect1d(left, right)
    low, high = mesh.vertices[:, 1].min(), mesh.vertices[:, 1].max()
    if len(shared):
        height = float(mesh.welded_vertices[shared, 1].min())
        if low + 0.05 * (high - low) < height < high - 0.1 * (high - low):
            return height
    return float(high - 0.35 * (high - low))


class LowerBody:
    """The measures of the avatar that pants need."""

    def __init__(self, body_mesh, landmarks, waist_y: float, hem_y: float):
        vertices = np.asarray(body_mesh.vertices, dtype=np.float64)
        self.height = float(np.ptp(vertices[:, 1]))
        self.landmarks = landmarks
        self.waist_y, self.hem_y = waist_y, hem_y
        self.crotch_y = body_crotch_y(landmarks, self.height)
        solid, _ = body_without_arms(body_mesh, landmarks)
        self.collision = solid
        self.solid = np.asarray(solid.vertices)
        labels = label_body_vertices(vertices, landmarks, self.height)
        kept = cKDTree(self.solid).query(vertices)[0] < 1e-9  # not part of an arm
        legs = vertices[(labels == PART_LEG) | ((labels == PART_ARM) & kept)]
        middle = (landmarks["left-hip"][0] + landmarks["right-hip"][0]) / 2
        self.middle_x = float(middle)
        self.legs = {}
        for side in ("left", "right"):
            sign = np.sign(landmarks[f"{side}-hip"][0] - middle) or 1.0
            self.legs[side] = legs[(legs[:, 0] - middle) * sign > 0]

    def torso_slab(self, y: float) -> np.ndarray:
        near = self.solid[np.abs(self.solid[:, 1] - y) < 0.018 * self.height]
        return near[np.abs(near[:, 0] - self.middle_x) < 0.2 * self.height]

    def leg_slab(self, side: str, y: float) -> np.ndarray:
        leg = self.legs[side]
        return leg[np.abs(leg[:, 1] - y) < 0.018 * self.height]


def rest_shape(mesh, segmentation, scale_y: float, body: LowerBody, fit: str) -> np.ndarray:
    """The designed pieces at the size this avatar needs (metres, centred)."""
    ease = EASE[fit]
    center = (mesh.vertices.min(0) + mesh.vertices.max(0)) / 2
    rest = (mesh.vertices - center) * scale_y
    crotch = (garment_crotch(mesh, segmentation) - center[1]) * scale_y
    top, bottom = float(rest[:, 1].max()), float(rest[:, 1].min())
    to_body = lambda y: np.interp(y, [bottom, crotch, top], [body.hem_y, body.crotch_y, body.waist_y])
    band = 0.025 * (top - bottom)
    original = rest.copy()

    # Hips and waist: one section around both legs.
    levels = np.linspace(crotch, top, 7)
    factors, centres, known = [], [], []
    for level in levels:
        cloth = original[np.abs(original[:, 1] - level) < band]
        slab = body.torso_slab(float(to_body(level)))
        if len(cloth) < 12 or len(slab) < 20:
            continue
        share = (level - crotch) / max(top - crotch, 1e-6)  # 1 at the waist
        wanted = ease["hip"] + (ease["waist"] - ease["hip"]) * float(_smoothstep(2.0 * share - 1.0))
        factors.append(np.clip((_perimeter(slab) + wanted) / _perimeter(cloth), 0.7, 1.8))
        centres.append(_centre(cloth))
        known.append(level)
    if len(known) < 3:
        raise SewingError("No se pudo medir la cadera para la prenda.")
    centres = np.array(centres)

    upper = np.flatnonzero(original[:, 1] >= crotch - 3 * band)
    scale = np.interp(original[upper, 1], known, factors)
    weight = _smoothstep((original[upper, 1] - (crotch - 3 * band)) / (4 * band))
    for axis in (0, 2):
        middle = np.interp(original[upper, 1], known, centres[:, axis])
        rest[upper, axis] = middle + (original[upper, axis] - middle) * (1.0 + weight * (scale - 1.0))

    # Legs: each tube around its own axis, keeping the cut (flare stays a flare).
    for side in ("left", "right"):
        ids = _side_vertices(mesh, segmentation, side)
        ids = ids[original[ids, 1] < crotch + band]
        levels = np.linspace(bottom + band, crotch - 1.5 * band, 12)
        needed, centres, known = [], [], []
        for level in levels:
            cloth = original[ids][np.abs(original[ids, 1] - level) < band]
            slab = body.leg_slab(side, float(to_body(level)))
            if len(cloth) < 8 or len(slab) < 12:
                continue
            # Near the ankle the ease shrinks: loose pants are loose at the thigh.
            low = (level - bottom) / max(crotch - bottom, 1e-6)
            needed.append((_perimeter(slab) + ease["leg"] * (0.4 + 0.6 * min(low, 1.0))) / _perimeter(cloth))
            centres.append(_centre(cloth))
            known.append(level)
        if len(known) < 3:
            continue
        centres = np.array(centres)
        design = float(np.median(needed[-3:]))  # what the upper thigh needs
        # Widening for the thigh fades towards the hem: a flared leg is already
        # wide there and would grow into the other one.
        share = (np.array(known) - known[0]) / max(known[-1] - known[0], 1e-6)
        carried = 1.0 + (design - 1.0) * (0.25 + 0.75 * share) if design > 1.0 else design
        per_level = np.clip(np.maximum(needed, carried), 0.6, 2.0)
        scale = np.interp(original[ids, 1], known, per_level)
        weight = 1.0 - _smoothstep((original[ids, 1] - (crotch - 3 * band)) / (4 * band))
        for axis in (0, 2):
            middle = np.interp(original[ids, 1], known, centres[:, axis])
            rest[ids, axis] = rest[ids, axis] + weight * (
                middle + (original[ids, axis] - middle) * scale - rest[ids, axis]
            )
    return rest


def open_legs(points: np.ndarray, weights: np.ndarray, body: LowerBody, angle: float) -> np.ndarray:
    result = points.copy()
    for side in ("left", "right"):
        pivot = body.landmarks[f"{side}-hip"]
        sign = np.sign(pivot[0] - body.middle_x) or 1.0
        rows = np.flatnonzero((weights > 0) & ((points[:, 0] - body.middle_x) * sign > 0))
        theta = sign * angle * weights[rows]
        offset = points[rows] - pivot
        result[rows, 0] = pivot[0] + np.cos(theta) * offset[:, 0] - np.sin(theta) * offset[:, 1]
        result[rows, 1] = pivot[1] + np.sin(theta) * offset[:, 0] + np.cos(theta) * offset[:, 1]
    return result


def _leg_weights(points: np.ndarray, body: LowerBody) -> np.ndarray:
    """How much each point follows its leg: 0 above the crotch, 1 below the thigh."""
    return _smoothstep((body.crotch_y + 0.03 * body.height - points[:, 1]) / (0.10 * body.height))


def place_pieces(mesh, segmentation, rest, body: LowerBody) -> np.ndarray:
    """Put the pieces around hips and legs (legs open)."""
    crotch = (garment_crotch(mesh, segmentation) - (mesh.vertices[:, 1].min() + mesh.vertices[:, 1].max()) / 2)
    crotch *= float(np.ptp(rest[:, 1]) / np.ptp(mesh.vertices[:, 1]))
    top, bottom = float(rest[:, 1].max()), float(rest[:, 1].min())
    band = 0.03 * (top - bottom)
    start = rest.copy()
    start[:, 1] = np.interp(rest[:, 1], [bottom, crotch, top], [body.hem_y, body.crotch_y, body.waist_y])

    # Hips: centred on the body section at every height.
    levels = np.linspace(crotch, top, 8)
    shift, known = [], []
    for level in levels:
        cloth = rest[np.abs(rest[:, 1] - level) < band]
        slab = body.torso_slab(float(np.interp(level, [crotch, top], [body.crotch_y, body.waist_y])))
        if len(cloth) > 8 and len(slab) > 15:
            shift.append(_centre(slab) - _centre(cloth))
            known.append(level)
    shift = np.array(shift)
    for axis in (0, 2):
        start[:, axis] = rest[:, axis] + np.interp(rest[:, 1], known, shift[:, axis])

    # Legs: threaded onto hip -> knee -> ankle.
    for side in ("left", "right"):
        ids = _side_vertices(mesh, segmentation, side)
        ids = ids[rest[ids, 1] < crotch + 2 * band]
        bones = [body.landmarks[f"{side}-{name}"] for name in ("hip", "knee", "ankle")]
        chain = _ArmChain(*bones)
        heights = np.linspace(bottom, crotch - band, 14)
        middles = []
        for level in heights:
            near = ids[np.abs(rest[ids, 1] - level) < band]
            middles.append(_centre(rest[near]) if len(near) > 3 else np.full(3, np.nan))
        middles = np.array(middles)
        valid = np.isfinite(middles[:, 0])
        own_x = np.interp(rest[ids, 1], heights[valid], middles[valid, 0])
        own_z = np.interp(rest[ids, 1], heights[valid], middles[valid, 2])
        # Point of the leg bones at the same height.
        order = np.argsort(chain.points[:, 1])
        axis_x = np.interp(start[ids, 1], chain.points[order, 1], chain.points[order, 0])
        axis_z = np.interp(start[ids, 1], chain.points[order, 1], chain.points[order, 2])
        weight = 1.0 - _smoothstep((rest[ids, 1] - (crotch - 2 * band)) / (4 * band))
        start[ids, 0] += weight * (axis_x + (rest[ids, 0] - own_x) - start[ids, 0])
        start[ids, 2] += weight * (axis_z + (rest[ids, 2] - own_z) - start[ids, 2])

    # A wide leg is wider than the gap between the legs. Each must be on its own
    # side before they are opened (which way a point turns depends on its side),
    # and again after, or they tangle into one.
    _keep_apart(start, mesh, segmentation, body)
    start = open_legs(start, _leg_weights(start, body), body, LEG_OPEN_ANGLE)
    _keep_apart(start, mesh, segmentation, body)
    return start


def _keep_apart(points: np.ndarray, mesh, segmentation, body: LowerBody) -> None:
    """Move every point of each leg onto that leg's side of the centre plane."""
    weight = _leg_weights(points, body)
    for side in ("left", "right"):
        ids = np.setdiff1d(
            _side_vertices(mesh, segmentation, side),
            _side_vertices(mesh, segmentation, "right" if side == "left" else "left"),
        )
        sign = np.sign(body.landmarks[f"{side}-hip"][0] - body.middle_x) or 1.0
        own = (points[ids, 0] - body.middle_x) * sign
        points[ids, 0] = body.middle_x + sign * _own_side(own, points[ids, 1], 0.028 * weight[ids])


def _own_side(own: np.ndarray, heights: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """Distance from the centre plane, with every leg section kept beyond `keep`.

    A section that reaches past it is squeezed between `keep` and its outer side.
    Pushing only the points that crossed would flatten them into a sheet between
    the legs, which stays trapped there as loose cloth.
    """
    levels = np.linspace(heights.min(), heights.max(), 40)
    band = (levels[1] - levels[0]) * 1.5
    inner, outer = np.full(len(levels), np.nan), np.full(len(levels), np.nan)
    for index, level in enumerate(levels):
        section = own[np.abs(heights - level) < band]
        if len(section):
            inner[index], outer[index] = section.min(), section.max()
    known = np.isfinite(inner)
    low = np.minimum(np.interp(heights, levels[known], inner[known]), own)
    high = np.maximum(np.interp(heights, levels[known], outer[known]), own)
    squeezed = keep + (own - low) * np.maximum(high - keep, 0.0) / np.maximum(high - low, 1e-6)
    return np.maximum(np.where(low < keep, squeezed, own), keep)


def waist_pins(mesh: GarmentMesh, main_faces: np.ndarray) -> np.ndarray:
    """Welded ids of the top opening of the garment."""
    points = mesh.welded_vertices
    welded = mesh.weld[mesh.faces[main_faces]]
    used = np.unique(welded)
    top, bottom = points[used, 1].max(), points[used, 1].min()
    open_ids = np.unique(boundary_edges(welded))
    pins = open_ids[points[open_ids, 1] > top - 0.08 * (top - bottom)]
    if len(pins) < 12:
        pins = used[points[used, 1] > top - 0.025 * (top - bottom)]
    return pins


def _snap_to_waist(points: np.ndarray, body: LowerBody) -> np.ndarray:
    """Move held points onto the body (plus 6 mm), keeping their height."""
    result = points.copy()
    for index, point in enumerate(points):
        slab = body.torso_slab(float(point[1]))
        if len(slab) < 20:
            continue
        middle = _centre(slab)
        direction = point[[0, 2]] - middle[[0, 2]]
        distance = np.linalg.norm(direction)
        if distance < 1e-6:
            continue
        direction /= distance
        offsets = slab[:, [0, 2]] - middle[[0, 2]]
        along = offsets @ direction
        beside = np.abs(offsets[:, 0] * direction[1] - offsets[:, 1] * direction[0])
        near = along[(beside < 0.025) & (along > 0)]
        if len(near):
            result[index, [0, 2]] = middle[[0, 2]] + direction * (near.max() + 0.006)
    return result


def main_faces_of(mesh: GarmentMesh) -> np.ndarray:
    """Faces of the cloth itself; small loose parts (buttons, loops) are left out."""
    welded = mesh.welded_faces
    part = connected_faces(len(welded), face_adjacency(welded))
    size = np.bincount(part)
    return size[part] > 0.05 * len(welded)


def held_faces(mesh: GarmentMesh, main: np.ndarray) -> np.ndarray:
    """Keep only cloth joined to the waist: anything else would fall to the floor."""
    welded = mesh.welded_faces
    kept = np.flatnonzero(main)
    part = connected_faces(len(kept), face_adjacency(welded[kept]))
    size = np.bincount(part)
    pins = waist_pins(mesh, main)
    # A part is held if it reaches the waist or shares enough vertices with one that does.
    held = {int(k) for k in np.unique(part[np.isin(welded[kept], pins).any(axis=1)]) if size[k] > 0}
    while True:
        reached = np.unique(welded[kept][np.isin(part, list(held))])
        touching = np.isin(welded[kept], reached).any(axis=1)
        extra = {int(k) for k in np.unique(part[touching])} - held
        if not extra:
            break
        held |= extra
    result = np.zeros(len(main), dtype=bool)
    result[kept[np.isin(part, list(held))]] = True
    return result


def slit_stitches(mesh: GarmentMesh, main: np.ndarray, source: np.ndarray) -> np.ndarray:
    """Stitches for seams the model leaves open by a hair (vertices not shared).

    Only between open edges in the middle of the garment: the waist and the leg
    openings stay open.
    """
    points = mesh.welded_vertices
    welded = mesh.weld[mesh.faces[main]]
    used = np.unique(welded)
    top, bottom = points[used, 1].max(), points[used, 1].min()
    size = top - bottom
    open_ids = np.unique(boundary_edges(welded))
    inner = open_ids[(points[open_ids, 1] < top - 0.08 * size) & (points[open_ids, 1] > bottom + 0.06 * size)]
    pairs = []
    if len(inner) >= 2:
        pairs = inner[cKDTree(points[inner]).query_pairs(0.006 * size, output_type="ndarray")].tolist()
    # An overlap (the fly flap) rests an open edge on other cloth without sharing
    # vertices: stitch it to the cloth it touches, up to the waist.
    edges = welded[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    linked = {(int(a), int(b)) for a, b in edges} | {(int(b), int(a)) for a, b in edges}
    tree = cKDTree(points[used])
    for vertex in open_ids:
        for other in used[tree.query_ball_point(points[vertex], 0.001 * size)]:
            if other != vertex and (int(vertex), int(other)) not in linked:
                pairs.append([vertex, other])
                break
    if not pairs:
        return np.zeros((0, 2), dtype=int)
    first_copy = np.full(len(points), -1)
    first_copy[source[::-1]] = np.arange(len(source))[::-1]
    stitches = first_copy[np.array(pairs)]
    return stitches[(stitches >= 0).all(axis=1)]


def sew_on_body(
    blender: str,
    mesh: GarmentMesh,
    segmentation: Segmentation,
    body_mesh: trimesh.Trimesh,
    landmarks: dict[str, np.ndarray],
    scale_y: float,
    waist_y: float,
    hem_y: float,
    fit: str = "regular",
    edits: dict | None = None,
    timeout_seconds: int | None = None,
) -> tuple[np.ndarray, dict]:
    """Return final positions for `mesh.vertices` and a report."""
    body = LowerBody(body_mesh, landmarks, waist_y, hem_y)
    main = held_faces(mesh, main_faces_of(mesh))
    cloth = GarmentMesh(mesh.vertices, mesh.faces[main], None, mesh.weld)
    cloth_pieces = Segmentation(segmentation.labels[main], segmentation.pieces, segmentation.method)

    rest = rest_shape(mesh, segmentation, scale_y, body, fit)
    if edits:
        rest = apply_edits(rest, mesh.faces, mesh.weld, segmentation, edits)
    placed = place_pieces(mesh, segmentation, rest, body)

    faces, source, piece_of, sew = split_pieces(cloth, cloth_pieces)
    slits = slit_stitches(mesh, main, source)
    mesh_slits = source[slits]
    sew = np.concatenate((sew, slits))
    rest_welded = _welded_mean(rest, mesh.weld)
    placed_welded = _welded_mean(placed, mesh.weld)
    rest_pieces, start = rest_welded[source], placed_welded[source]
    pinned_ids = waist_pins(mesh, main)
    pinned = np.isin(source, pinned_ids)

    full = (rest_pieces, source, piece_of)
    simplified = len(source) > SIMULATION_LIMIT
    if simplified:
        # Pins follow their vertex into the light copy (any member pinned).
        marker = np.column_stack((rest_pieces, start))
        rest_pieces, start, faces, sew, piece_of = simplify_pieces(
            rest_pieces, start, faces, sew, piece_of, SIMULATION_TARGET
        )
        _, nearest = cKDTree(rest_pieces).query(marker[pinned, :3])
        pinned = np.zeros(len(rest_pieces), dtype=bool)
        pinned[nearest] = True

    # Legs apart while sewing, so no cloth is trapped between the thighs.
    vertices = np.asarray(body.collision.vertices, dtype=np.float64)
    body_open = open_legs(vertices, _leg_weights(vertices, body), body, LEG_OPEN_ANGLE)
    volume = BodyVolume(body_open, body.collision.faces, close_gaps=False)

    apart = start.copy()
    for index, name in enumerate(segmentation.pieces):
        rows = piece_of == index
        if "front" in name:
            apart[rows, 2] += PIECE_SPREAD
        elif "back" in name:
            apart[rows, 2] -= PIECE_SPREAD
    apart, _ = volume.push_out(apart, margin=0.006, tolerance=0.0)
    apart[pinned] = _snap_to_waist(start[pinned], body)

    final, output = _run_blender(
        blender, timeout_seconds, start=apart, rest=rest_pieces, faces=faces, sew=sew,
        body_open=body_open, body_vertices=vertices, body_faces=np.asarray(body.collision.faces),
        pins=np.flatnonzero(pinned),
    )
    gap = np.linalg.norm(final[sew[:, 0]] - final[sew[:, 1]], axis=1)
    # Sound pants close within millimetres; layered or frilled models do not.
    if np.median(gap) > 0.006 or np.percentile(gap, 95) > MAX_SEAM_GAP:
        raise SewingError("Quedaron costuras abiertas al coser la prenda.")

    report = {"seam_vertex_pairs": int(len(sew)), "waist_pins": int(pinned.sum())}
    for key in ("SEAM_GAP_MEDIAN", "SEAM_GAP_P95", "PENETRATION_TRIANGLE_PAIRS"):
        match = re.search(rf"{key}=([\d.]+)", output)
        if match:
            report[key.lower()] = float(match.group(1))
    if simplified:
        rest_pieces, source, final = full[0], full[1], transfer(
            full[0], full[2], rest_pieces, final, faces, piece_of
        )

    # Close the seams, smooth the solver noise and lift what is inside the body.
    welded = np.zeros((int(mesh.weld.max()) + 1, 3))
    np.add.at(welded, source, final)
    count = np.bincount(source, minlength=len(welded))
    welded /= np.maximum(count, 1)[:, None]
    cloth_welded = mesh.weld[mesh.faces[main]]
    welded = _smooth(welded, cloth_welded)
    volume = BodyVolume(vertices, body.collision.faces, close_gaps=False)
    used = np.flatnonzero(count)
    welded[used], lifted = volume.push_out(welded[used], margin=0.003, tolerance=0.001, max_push=0.03)
    report["vertices_lifted"] = int(lifted)
    # Hair-wide slits of the model were stitched: end both sides at one point.
    for first, second in mesh_slits:
        welded[first] = welded[second] = (welded[first] + welded[second]) / 2

    # Loose extras ride on the cloth under them.
    extras = np.setdiff1d(np.unique(mesh.weld[mesh.faces[~main]]), used)
    if len(extras):
        zero = np.zeros(len(welded), dtype=int)
        local_ids, local_faces = np.unique(cloth_welded, return_inverse=True)
        welded[extras] = transfer(
            rest_welded[extras], zero[extras], rest_welded[local_ids], welded[local_ids],
            local_faces.reshape(-1, 3), zero[local_ids],
        )
    report["loose_parts_vertices"] = int(len(extras))
    return welded[mesh.weld], report
