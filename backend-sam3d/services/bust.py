"""Bust, measured and shaped on its own (independent of the other body factors).

Measuring: a silhouette barely shows depth, so a monocular depth network
(Depth Anything V2 Small, run locally with OpenCV) gives the relief of the chest
in the photo, also in frontal views. It is compared with the depth of the body
the model predicted, drawn over the photo: that body already has the pose, the
lean, the neck and a flat chest, so what the photo has on top of it at the
bust, side by side, is the bust. The same comparison gives the scale (the
network's depth has no units). A body with a woman's waist and hips whose chest
cannot be read (thick knit, arms in front) gets a small bust, not a flat chest.

Shaping: the predicted chest is flattened back to the ribcage and each breast is
rebuilt there as a teardrop (long upper slope, round lower pole, slightly turned
outwards) whose footprint grows with its projection.

Limits: clothes, hair or folded arms in front of the chest change what is
measured; a padded or loose garment reads as body. The value is a mannequin
proportion for dressing, not a body measurement.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
import trimesh

# Bust from the photo (metres of the `bust` factor; the breast projects 0.8 of it).
# Calibrated on Mujer_2/3/4 and three men (see DOCUMENTACION_COMPLEXION.md):
# men stand out of the predicted body by 1.5-2.5 cm, women by 6-7 cm.
FLAT_RELIEF = 0.032  # below this the chest reads as flat
RELIEF_ZERO = 0.028  # relief that would mean no bust at all
RELIEF_GAIN = 2.0  # bust per metre of relief beyond RELIEF_ZERO
MAX_BUST = 0.11  # metres
# Women's waist is narrower against the hips: 1.35-1.46 times in the test bodies,
# men 1.14-1.24. From CURVES on, a chest the photo cannot read gets SMALL_BUST.
CURVES = 1.30
CLEAVAGE = 0.013  # metres from the middle of the chest to the inner edge of each breast
SMALL_BUST = 0.045
BUST_ZONE = (0.48, 0.82)  # share of the hip-to-neck axis
BELOW_BUST = (0.36, 0.46)
TORSO = (0.25, 0.98)
HALF_CHEST = 0.15  # metres either side of the middle


def depth_model_path() -> Path:
    configured = os.environ.get("ONDRESSME_DEPTH_MODEL")
    return Path(configured) if configured else Path.home() / ".ondressme" / "models" / "depth_anything_v2_small.onnx"


def relative_depth(image_rgb: np.ndarray) -> np.ndarray | None:
    """Inverse relative depth (larger = closer), or None without the model."""
    path = depth_model_path()
    if not path.is_file():
        return None
    network = cv2.dnn.readNetFromONNX(str(path))
    height, width = image_rgb.shape[:2]
    scale = 518 / max(height, width)
    size = tuple(max(14, int(round(side * scale / 14)) * 14) for side in (width, height))
    small = cv2.resize(image_rgb, size, interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    small = (small - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    network.setInput(small.transpose(2, 0, 1)[None].astype(np.float32))
    depth = cv2.resize(np.squeeze(network.forward()), (width, height))
    return cv2.GaussianBlur(depth, (0, 0), max(height / 700, 1.0))


def _hip_to_waist(vertices: np.ndarray, landmarks) -> float | None:
    """Width of the body at the hips over that at the waist (arms left out)."""
    from services.body_shape import _torso_frame
    from services.body_skeleton import without_arms

    hip, up, length, lateral, _ = _torso_frame(landmarks)
    relative = vertices - hip
    height = float(np.ptp(relative @ up))
    body, _ = without_arms(vertices, landmarks, height)
    relative = body - hip
    level = relative @ up / length
    across = relative @ lateral

    def width(at):
        near = across[np.abs(level - at) < 0.03]
        return float(np.percentile(near, 98) - np.percentile(near, 2)) if len(near) > 20 else None

    hips, waist = width(0.0), width(0.4)
    return hips / waist if hips and waist else None


def _relief(image_rgb, mask, vertices, faces, landmarks, focal) -> float | None:
    """How far the bust stands out of the predicted body in the photo (metres), or None."""
    from services.body_shape import _part_image, _project, _torso_frame, vertex_parts

    depth = relative_depth(image_rgb)
    if depth is None:
        return None
    height, width = mask.shape
    pixels = _project(vertices, focal, (width, height))
    parts = _part_image(pixels, vertices[:, 2], faces, vertex_parts(vertices, landmarks), (width, height))
    mesh_z = np.full((height, width), np.nan, np.float32)
    triangles = np.round(pixels[faces]).astype(np.int32)
    face_z = vertices[:, 2][faces].mean(axis=1)
    for index in np.argsort(-face_z):
        cv2.fillConvexPoly(mesh_z, triangles[index], float(face_z[index]))

    ys, xs = np.nonzero((parts == 2) & mask & np.isfinite(mesh_z))
    if len(ys) < 200:
        return None
    z = mesh_z[ys, xs].astype(np.float64)
    points = np.stack([(xs - width / 2) * z / focal, (ys - height / 2) * z / focal, z], axis=1)
    hip, up, length, lateral, forward = _torso_frame(landmarks)
    level = (points - hip) @ up / length
    across = (points - hip) @ lateral
    torso = (level > TORSO[0]) & (level < TORSO[1]) & (np.abs(across) < 0.25)
    zone = (level > BUST_ZONE[0]) & (level < BUST_ZONE[1]) & (np.abs(across) < HALF_CHEST)
    below = (level > BELOW_BUST[0]) & (level < BELOW_BUST[1]) & (np.abs(across) < HALF_CHEST)

    # Photo depth = scale * nearness of the predicted body + a tilted plane, fitted
    # on the torso around the bust (robustly: hair, folds and hands are outliers).
    seen = depth[ys, xs].astype(np.float64)
    terms = np.column_stack([-z, np.ones_like(z), across, level])
    used = torso & ~zone
    if used.sum() < 100:
        return None
    rows = np.flatnonzero(used)
    for _ in range(4):
        coef = np.linalg.lstsq(terms[rows], seen[rows], rcond=None)[0]
        residual = np.abs(seen[used] - terms[used] @ coef)
        rows = np.flatnonzero(used)[residual < 2.5 * np.median(residual) + 1e-9]
    if coef[0] <= 0:
        return None
    excess = (seen - terms @ coef) / coef[0]  # metres in front of the predicted body
    if below.sum() < 20:
        return None
    reference = float(np.median(excess[below]))
    # Each breast on its own: hair, a turned torso or an arm can hide one of them.
    sides = [excess[torso & zone & (across * side > 0.03)] for side in (-1, 1)]
    if max(len(values) for values in sides) < 30:
        return None
    relief = max(float(np.percentile(values, 90)) for values in sides if len(values) >= 30) - reference
    # Turned away from the camera, the bust comes forward partly sideways.
    towards = float(np.clip(forward @ (-hip / np.linalg.norm(hip)), 0.6, 1.0))
    return relief / towards


def measure_bust(image_rgb, mask, vertices, faces, landmarks, focal) -> float | None:
    """Bust (metres) seen in the photo; inputs in camera coordinates.

    It does not depend on what the body model predicted for the chest.
    0 when the chest reads as flat; None when it cannot be measured.
    """
    relief = _relief(image_rgb, mask, vertices, faces, landmarks, focal)
    if relief is None:
        return None
    curves = _hip_to_waist(vertices, landmarks)
    small = SMALL_BUST if curves is not None and curves >= CURVES else 0.0
    if relief <= FLAT_RELIEF:
        return small
    return float(np.clip(max((relief - RELIEF_ZERO) * RELIEF_GAIN, small), 0.0, MAX_BUST))


def _neighbour_mean(values: np.ndarray, edges: np.ndarray, degree: np.ndarray) -> np.ndarray:
    total = np.zeros_like(values)
    np.add.at(total, edges[:, 0], values[edges[:, 1]])
    np.add.at(total, edges[:, 1], values[edges[:, 0]])
    return total / degree


def refine_region(vertices: np.ndarray, faces: np.ndarray, region: np.ndarray):
    """Halve the edges inside `region` (per vertex mask) without opening cracks.

    The chest of the body model is too coarse to describe a round form. Original
    vertices keep their indices; new ones are appended.
    """
    edges = np.sort(faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    unique = np.unique(edges, axis=0)
    split = unique[region[unique].all(axis=1)]
    if not len(split):
        return vertices, faces
    middle = {(int(a), int(b)): len(vertices) + i for i, (a, b) in enumerate(split)}
    points = np.vstack((vertices, (vertices[split[:, 0]] + vertices[split[:, 1]]) / 2))

    result = []
    for face in faces.tolist():
        mids = [middle.get(tuple(sorted((face[i], face[(i + 1) % 3])))) for i in range(3)]
        count = sum(m is not None for m in mids)
        if count == 0:
            result.append(face)
            continue
        if count == 3:
            a, b, c = face
            ab, bc, ca = mids
            result += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
            continue
        # Rotate so the split edge(s) come first, keeping the winding.
        for turn in range(3):
            order = [face[(turn + i) % 3] for i in range(3)]
            marks = [mids[(turn + i) % 3] for i in range(3)]
            if marks[0] is not None and (count == 1 or marks[1] is not None):
                break
        a, b, c = order
        if count == 1:
            result += [[a, marks[0], c], [marks[0], b, c]]
        else:
            result += [[a, marks[0], c], [marks[0], marks[1], c], [marks[0], b, marks[1]]]
    return points, np.asarray(result, dtype=faces.dtype)


def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def breast_proportions(size: float, shoulder_width: float) -> dict[str, float]:
    """Dimensions (metres) of one breast for a measured bust `size` (0.8 of it is the projection).

    From anatomy: the base sits on the chest wall from the edge of the sternum to
    the front of the armpit, about 11 cm across on a small bust and 16 cm on a
    large one; it grows less than the projection does. The fullest point (where
    the nipple would be) sits low in the base: the upper pole is long, the lower
    one short. A larger breast reaches further towards the armpit and its weight
    pulls the lower pole down over the fold.
    """
    projection = 0.80 * size
    apart = float(np.clip(0.26 * shoulder_width, 0.082, 0.10))
    radius = 0.046 + 0.36 * projection  # half the width of the base
    heavy = float(np.clip((projection - 0.025) / 0.05, 0.0, 1.0))  # 0 small .. 1 large
    return {
        "apart": apart,  # fullest point from the middle of the chest
        "inner": apart - CLEAVAGE,  # to the edge of the sternum: the gap between them stays
        "outer": radius * (1.05 + 0.25 * heavy),  # towards the armpit, more when larger
        "upper": max(radius * (1.40 + 0.30 * heavy), 0.095),  # long upper pole from the 2nd rib, melting into the chest
        "lower": radius * (0.95 + 0.30 * heavy),  # full, round lower pole: the mass hangs below the tip
        "half_width": radius * (1.05 + 0.25 * heavy),
        "projection": projection,
        "drop": projection * 0.30 * heavy,  # the whole breast settles, more when heavier
        "heavy": heavy,
        "outward": 0.12 + 0.10 * heavy,  # they point a little outwards, more when larger
    }


# Profiles along each ray from the fullest point (r = 0) to the edge of the base (r = 1).
# Below: an arc, (1 - r^2)^ROUND, full all the way down and turning in at the fold.
# Above: (1 - r^2.5)^2, flat at the fullest point, a straight slope, then concave
# where it melts into the chest (the teardrop of a side view). Neither profile has a
# second bend near the tip, which is what folded a band across the lower pole.
ROUND = 0.55
SLOPE = (2.5, 2.0)
FULLEST = 0.645  # height of the fullest point, share of the hip-to-neck axis (about the 4th rib)


def breast_base(du: np.ndarray, dv: np.ndarray, shape: dict[str, float]) -> np.ndarray:
    """1 at the fullest point, falling evenly to 0 at the edge of the base (no steep step)."""
    across = du / np.where(du >= 0, shape["outer"], shape["inner"])
    vertical = dv / np.where(dv >= 0, shape["upper"], shape["lower"])
    return np.clip(1.0 - across ** 2 - vertical ** 2, 0.0, 1.0)


def breast_height(du: np.ndarray, dv: np.ndarray, shape: dict[str, float]) -> np.ndarray:
    """How far the chest wall comes forward at (du outwards, dv up) from the fullest point, 0..1.

    One value per point, so the surface can never fold over itself. The footprint
    is four quarter-ellipses (inner, outer, upper, lower extents) and the profile
    changes with the direction: round and crisp below, a long soft slope above.
    """
    across = du / np.where(du >= 0, shape["outer"], shape["inner"])
    vertical = dv / np.where(dv >= 0, shape["upper"], shape["lower"])
    radius = np.clip(np.sqrt(across ** 2 + vertical ** 2), 0.0, 1.0)
    towards = vertical / np.maximum(radius, 1e-9)  # +1 straight above, -1 straight below
    rounded = (1.0 - radius ** 2) ** ROUND
    # Flat at the fullest point (the round lower pole shapes it), then a straight
    # slope that melts into the chest with no step.
    sloped = (1.0 - radius ** SLOPE[0]) ** SLOPE[1]
    # Round below and towards the armpit; sloped above and towards the sternum, so
    # the cleavage is a gentle valley and not a slot.
    inwards = np.clip(-across / np.maximum(radius, 1e-9), 0.0, 1.0)
    # Only the lower pole ends at a crisp fold; the sides melt into the chest like
    # the top (a round edge there made a small bust look like a disc stuck on). A
    # heavy breast fills out towards the armpit, so its sides get rounder.
    # The blend turns slowly with the direction: the two profiles differ most half
    # way out, and a quick turn there creased the breast across.
    start = 0.95 - 0.25 * shape["heavy"]
    upper = _smoothstep((np.maximum(towards, inwards) + start) / 1.7)
    return (1.0 - upper) * rounded + upper * sloped


def shape_bust(vertices, faces, landmarks, size: float):
    """(vertices, faces) with a bust projecting `size` metres. 0 changes nothing.

    Both breasts are built from the same dimensions, mirrored about the middle of
    the chest, as teardrops: a long upper slope, a full round lower pole, the tips
    turned a little outwards and pulled down by their weight.
    """
    from services.body_shape import _torso_frame

    size = float(np.clip(size, 0.0, MAX_BUST))
    if size < 5e-3:
        return vertices.copy(), faces.copy()
    hip, up, length, lateral, forward = _torso_frame(landmarks)
    shoulders = float(np.linalg.norm(landmarks["left-shoulder"] - landmarks["right-shoulder"]))
    shape = breast_proportions(size, shoulders)
    apart, half = shape["apart"], shape["half_width"]
    base = hip + up * FULLEST * length  # the fullest point of the breasts

    def coordinates(points):
        relative = points - base
        return relative @ lateral, relative @ up, relative @ forward

    def arm_distance(points):
        distance = np.full(len(points), np.inf)
        for side in ("left", "right"):
            for first, second in (("shoulder", "elbow"), ("elbow", "wrist")):
                start, end = landmarks[f"{side}-{first}"], landmarks[f"{side}-{second}"]
                axis = end - start
                t = np.clip((points - start) @ axis / (axis @ axis), 0.0, 1.0)
                distance = np.minimum(distance, np.linalg.norm(points - start - np.outer(t, axis), axis=1))
        return distance

    across, rise, depth = coordinates(vertices)
    near = (np.abs(across) < 0.12) & (np.abs(rise) < 0.06) & (depth > 0)
    if near.sum() < 10:
        return vertices.copy(), faces.copy()
    # Middle of this chest (the pose can shift it from the shoulder midpoint).
    middle = float((np.percentile(across[near], 3) + np.percentile(across[near], 97)) / 2)
    behind = float(np.median(depth[np.abs(rise) < 0.08][depth[np.abs(rise) < 0.08] > -0.2]))
    box = (
        (np.abs(across - middle) < apart + half + 0.05)
        & (rise < shape["upper"] + 0.05)
        & (rise > -shape["lower"] - 0.07)
        & (depth > behind)
        & (arm_distance(vertices) > 0.05)
    )
    vertices, faces = refine_region(vertices, faces, box)
    across, rise, depth = coordinates(vertices)
    # The hanging shape stretches the middle of the base: refine it once more.
    core = (
        (np.abs(np.abs(across - middle) - apart) < half)
        & (rise < shape["upper"] + 0.03)
        & (rise > -shape["lower"] - 0.01)
        & (depth > behind + 0.02)
        & (arm_distance(vertices) > 0.055)
    )
    vertices, faces = refine_region(vertices, faces, core)
    across, rise, depth = coordinates(vertices)
    # The round lower pole turns almost vertical at the fold: one more level over the
    # whole breast (a border inside it would show, the flattening runs faster on finer mesh).
    fold = (
        (np.abs(np.abs(across - middle) - apart) < half * 1.1)
        & (rise < shape["upper"] + 0.03) & (rise > -shape["lower"] - 0.02)
        & (depth > behind + 0.02)
        & (arm_distance(vertices) > 0.055)
    )
    vertices, faces = refine_region(vertices, faces, fold)
    across, rise, depth = coordinates(vertices)
    across = across - middle

    edges = np.unique(np.sort(faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1), axis=0)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=len(vertices)), 1)[:, None]
    free = _smoothstep((arm_distance(vertices) - 0.045) / 0.025)  # arms never move
    front = _smoothstep((depth - behind) / 0.04) * free

    # 1. Flatten whatever the model predicted there (its own bust and the fold
    # under it), back to the ribcage.
    reach_up, reach_down = 0.08, max(0.075, shape["lower"] * 1.05)
    footprint = front * np.exp(
        -((np.maximum(np.abs(across) - apart, 0.0) / (half * 1.15)) ** 4  # all of the sternum between them
          + (rise / np.where(rise > 0, reach_up, reach_down)) ** 4)
    )
    # The ribcage is a smooth surface fitted to the chest around the footprint
    # (averaging neighbours instead was too slow on the refined mesh and left the
    # model's fold as a crease across the new lower pole).
    def terms(a, r):
        return np.stack([np.ones_like(a), a, a ** 2, a ** 3, a ** 4, r, r ** 2, r ** 3, a * r, a ** 2 * r, a * r ** 2], axis=1)

    ring = (
        (footprint < 0.03) & (front > 0.5)
        & (np.abs(across) < apart + half * 1.15 + 0.07)
        & (rise < reach_up + 0.07) & (rise > -reach_down - 0.07)
    )
    wall = vertices.copy()
    if ring.sum() > 40:
        scale = 0.1  # keep the powers near 1
        design = terms(across[ring] / scale, rise[ring] / scale)
        weights = np.ones(int(ring.sum()))
        for _ in range(3):  # robust: hair, hands or a garment fold barely count
            coef, *_ = np.linalg.lstsq(design * weights[:, None], depth[ring] * weights, rcond=None)
            residual = np.abs(design @ coef - depth[ring])
            weights = 1.0 / np.maximum(residual / max(float(np.median(residual)) * 3.0, 1e-4), 1.0)
        ribs = terms(across / scale, rise / scale) @ coef
        # Pinned to the chest all around: what the fit misses at the edge of the
        # footprint is carried smoothly inside. Unpinned, a muscular chest stood
        # out of the fit at the top and left a level step across it.
        missed = depth[ring] - design @ coef
        inside = footprint > 1e-3  # only where it is used
        spot = np.stack([across, rise], axis=1)[inside]
        known = np.stack([across, rise], axis=1)[ring]
        pinned = np.zeros(len(spot))
        total = np.zeros(len(spot))
        for start in range(0, len(known), 256):
            gap = spot[:, None, :] - known[None, start:start + 256, :]
            kernel = np.exp(-(gap ** 2).sum(axis=2) / (2 * 0.03 ** 2))
            pinned += kernel @ missed[start:start + 256]
            total += kernel.sum(axis=1)
        ribs[inside] += pinned / np.maximum(total, 1e-9)
        # Never more than the model's bust (or the groove of its fold) could be: a pose the fit reads badly
        # (arms up, a hand on the chest) cannot tear the chest open.
        wall += np.outer(footprint * np.clip(ribs - depth, -0.05, 0.03), forward)
    for _ in range(15):  # spread the facets evenly over the new surface
        wall += 0.6 * footprint[:, None] * (_neighbour_mean(wall, edges, degree) - wall)

    # 2. One frame on the chest wall per side, mirrored so both are equal.
    normals = trimesh.Trimesh(wall, faces, process=False).vertex_normals
    w_across, w_rise, w_depth = coordinates(wall)
    w_across = w_across - middle
    sides = []
    for side in (-1.0, 1.0):
        spot = (np.hypot(w_across - side * apart, w_rise) < 0.035) & (w_depth > behind)
        if spot.sum() < 4:
            return vertices.copy(), faces.copy()
        normal = normals[spot].mean(axis=0)
        sides.append((
            side * float(normal @ lateral), float(normal @ up), float(normal @ forward),
            float(np.percentile(w_depth[spot], 70)),
        ))
    out_part, up_part, forward_part, wall_depth = np.mean(sides, axis=0)

    move = np.zeros_like(vertices)
    reached = np.zeros(len(vertices))
    for side in (-1.0, 1.0):
        axis = side * out_part * lateral + up_part * up + forward_part * forward
        axis /= np.linalg.norm(axis)
        tangent_up = up - axis * (up @ axis)
        tangent_up /= np.linalg.norm(tangent_up)
        tangent_out = np.cross(axis, tangent_up)
        if tangent_out @ (side * lateral) < 0:
            tangent_out = -tangent_out
        centre = base + lateral * (middle + side * apart) + forward * wall_depth
        du = (wall - centre) @ tangent_out
        dv = (wall - centre) @ tangent_up
        share = breast_height(du, dv, shape) * front * (w_depth > behind)
        # Melt the edge into the chest everywhere but along the fold: a few rounds
        # of averaging over the skin, held where the lower pole tucks in.
        vertical = dv / np.where(dv >= 0, shape["upper"], shape["lower"])
        across_ = du / np.where(du >= 0, shape["outer"], shape["inner"])
        towards = vertical / np.maximum(np.hypot(vertical, across_), 1e-9)
        melt = _smoothstep((towards + 0.95) / 1.2)
        peak = float(share.max())
        smooth = share.copy()
        for _ in range(40):
            smooth += 0.5 * front * (_neighbour_mean(smooth, edges, degree[:, 0]) - smooth)
        # Mixed by a weight that turns slowly: holding some points while averaging
        # their neighbours creased the breast at the border between them.
        share = share + melt * (smooth - share)
        if share.max() > 0:
            share *= peak / float(share.max())
        direction = axis + side * shape["outward"] * lateral
        direction /= np.linalg.norm(direction)
        offset = (
            np.outer(share * shape["projection"], direction)
            # The whole breast settles. Weighted by the even base, not by the height:
            # the height rises steeply at the fold and would fold the skin over itself.
            - np.outer(breast_base(du, dv, shape) * front * (w_depth > behind) * shape["drop"], up)
        )
        # The two footprints barely touch: adding them keeps the middle continuous.
        reached = np.maximum(reached, share)
        move += offset

    result = wall + move
    # Relax facets and the crease where the two sides meet, without losing volume.
    soften = (footprint > 0.05) | (reached > 0)
    weight = np.where(soften, free, 0.0)[:, None]
    for _ in range(22):  # the breast is refined twice: more, finer facets
        for step in (0.55, -0.57):
            result += step * weight * (_neighbour_mean(result, edges, degree) - result)
    return result, faces
