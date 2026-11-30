"""Bust, measured and shaped on its own (independent of the other body factors).

Measuring: a silhouette barely shows depth, so a monocular depth network
(Depth Anything V2 Small, run locally with OpenCV) gives the relief of the chest
in the photo, also in frontal views. Its depth has no units; the scale comes from
the roundness of thighs, arms and belly, whose size the predicted mesh knows.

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

# Chest relief (metres) read from the photo. Calibrated on the test photos: flat
# chests measure about 4.5 cm; below FLAT_RELIEF nothing is added (pectorals stay
# with the "chest" factor).
FLAT_REFERENCE = 0.045
FLAT_RELIEF = 0.055
RELIEF_GAIN = 2.3  # metres of bust per metre of relief (networks flatten relief)
MAX_BUST = 0.11  # metres
LEVELS = np.linspace(0.40, 0.95, 30)  # share of the hip-to-neck axis
LATERALS = np.linspace(-0.12, 0.12, 13)  # metres from the middle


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


def _relief(grid: np.ndarray) -> float | None:
    """How far the chest stands out from the line upper chest -> under the bust.

    `grid[i, j]` is the nearness at LEVELS[i], LATERALS[j] (NaN = not visible).
    """
    visible = np.isfinite(grid)
    columns = visible[:4].any(axis=0) & visible[-4:].any(axis=0)
    if columns.sum() < 4:
        return None
    grid = grid[:, columns]
    top = np.nanmedian(grid[-4:], axis=0)
    bottom = np.nanmedian(grid[:4], axis=0)
    ramp = (LEVELS - LEVELS[1]) / (LEVELS[-2] - LEVELS[1])
    residual = grid - (bottom + (top - bottom) * ramp[:, None])
    core = residual[(LEVELS > 0.55) & (LEVELS < 0.82)]
    values = core[np.isfinite(core)]
    return float(np.percentile(values, 85)) if len(values) > 20 else None


def measure_bust(image_rgb, mask, vertices, faces, landmarks, focal) -> float | None:
    """Bust projection (metres) seen in the photo; inputs in camera coordinates.

    It does not depend on what the body model predicted for the chest.
    0 when the chest reads as flat; None when it cannot be measured.
    """
    # Imported here: body_shape imports this module for the shaping step.
    from services.body_shape import _part_image, _project, _torso_frame, vertex_parts

    depth = relative_depth(image_rgb)
    if depth is None:
        return None
    height, width = mask.shape
    size = (width, height)
    codes = vertex_parts(vertices, landmarks)
    pixels = _project(vertices, focal, size)
    parts = _part_image(pixels, vertices[:, 2], faces, codes, size)
    mesh_z = np.zeros((height, width), np.float32)
    triangles = np.round(pixels[faces]).astype(np.int32)
    face_z = vertices[:, 2][faces].mean(axis=1)
    for index in np.argsort(-face_z):
        cv2.fillConvexPoly(mesh_z, triangles[index], float(face_z[index]))
    point = lambda p: _project(np.atleast_2d(p), focal, size)[0]

    # Scale of the depth map: compare how round limbs and belly look in it with
    # how round the mesh says they are (metres).
    scales = []

    def roundness(first, second, code, positions):
        a, b = point(first), point(second)
        axis = b - a
        if np.linalg.norm(axis) < 8:
            return
        normal = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis)
        for t in positions:
            center = a + axis * t
            reach = []
            for sign in (-1, 1):
                step = 0
                while step < width:
                    x, y = np.round(center + normal * sign * step).astype(int)
                    if not (0 <= x < width and 0 <= y < height) or parts[y, x] != code or not mask[y, x]:
                        break
                    step += 1
                reach.append(sign * step * 0.8)
            if reach[1] - reach[0] < 14:
                continue
            offsets = np.linspace(reach[0], reach[1], 31)
            samples = np.clip(np.round(center + normal * offsets[:, None]).astype(int), 0, [width - 1, height - 1])
            across = np.linspace(-1, 1, 31)
            in_photo = np.polyfit(across, depth[samples[:, 1], samples[:, 0]], 2)[0]
            in_mesh = np.polyfit(across, mesh_z[samples[:, 1], samples[:, 0]], 2)[0]
            if in_mesh > 0.004 and in_photo < 0:
                scales.append(-in_photo / in_mesh)

    hip, up, length, lateral, forward = _torso_frame(landmarks)
    for side in ("left", "right"):
        roundness(landmarks[f"{side}-hip"], landmarks[f"{side}-knee"], 4, np.linspace(0.25, 0.75, 5))
        roundness(landmarks[f"{side}-knee"], landmarks[f"{side}-ankle"], 4, np.linspace(0.25, 0.6, 4))
        roundness(landmarks[f"{side}-shoulder"], landmarks[f"{side}-elbow"], 3, np.linspace(0.35, 0.7, 3))
    roundness(hip, hip + up * length, 2, [0.15, 0.25, 0.35])
    if len(scales) < 5:
        return None

    photo = np.full((len(LEVELS), len(LATERALS)), np.nan)
    for i, level in enumerate(LEVELS):
        for j, side_offset in enumerate(LATERALS):
            x, y = np.round(point(hip + up * level * length + lateral * side_offset + forward * 0.11)).astype(int)
            if 0 <= x < width and 0 <= y < height and mask[y, x] and parts[y, x] != 3:
                photo[i, j] = depth[y, x]
    seen = _relief(photo)
    if seen is None:
        return None
    seen /= float(np.median(scales))
    if seen <= FLAT_RELIEF:
        return 0.0
    return float(np.clip((seen - FLAT_REFERENCE) * RELIEF_GAIN, 0.0, MAX_BUST))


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
    """Dimensions (metres) of one breast for a measured bust `size`.

    The base is always much larger than the projection (a narrow base with a long
    reach reads as a cone that floats off the chest).
    """
    apart = float(np.clip(0.24 * shoulder_width, 0.074, 0.098))
    return {
        "apart": apart,  # centre of the base from the middle of the chest
        "half_width": min(0.058 + 0.22 * size, apart * 0.99),  # no overlap in the middle
        "upper": 0.100 + 0.35 * size,  # long slope that starts high on the chest
        "lower": 0.055 + 0.22 * size,  # round underside
        "projection": 0.80 * size,
        "apex": -(0.008 + 0.16 * size),  # fullest point, below the base centre
        "drop": 0.004 + 0.16 * size,  # extra sag of the fuller part
        "outward": 0.20,  # the fullest part points slightly outwards
    }


def breast_height(du: np.ndarray, dv: np.ndarray, shape: dict[str, float]) -> np.ndarray:
    """How far the chest wall comes forward at (du outwards, dv up), 0..1.

    One value per point, so the surface can never fold over itself. Seen from
    the side: an almost straight slope above, a broad round end and a full curve
    below. Seen from the front: an egg whose narrow top leans to the armpit.
    """
    half, upper, lower, apex = shape["half_width"], shape["upper"], shape["lower"], shape["apex"]
    above = dv >= apex
    rise = np.clip((dv - apex) / (upper - apex), 0.0, 1.0)
    fall = np.clip((apex - dv) / (lower + apex), 0.0, 1.0)
    width = half * np.where(above, 1.0 - 0.18 * rise, 1.0)
    centre = np.where(above, 0.16 * half * rise, 0.0)
    across = (du - centre) / width
    vertical = np.where(above, rise, fall)
    radius = np.clip(np.sqrt(across ** 2 + vertical ** 2), 0.0, 1.0)
    # Round everywhere, blending towards a straight slope straight above. Both are
    # flat at the middle, so there is no tip.
    # Only underneath does it meet the chest sharply (the fold); at the sides and
    # above it melts into the chest.
    downward = np.clip(np.where(above, 0.0, fall / np.maximum(radius, 1e-9)), 0.0, 1.0)
    rounded = np.clip(1.0 - radius ** 2, 0.0, None) ** (0.80 - 0.25 * downward ** 2)
    slope = 1.0 - radius ** 1.5
    upward = np.where(above, rise / np.maximum(radius, 1e-9), 0.0)
    upward = np.clip(upward, 0.0, 1.0) ** 2
    return (1.0 - upward) * rounded + upward * slope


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
    base = hip + up * 0.665 * length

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
        & (rise < shape["upper"] * 0.7)
        & (rise > -shape["lower"] - 0.01)
        & (depth > behind + 0.02)
        & (arm_distance(vertices) > 0.055)
    )
    vertices, faces = refine_region(vertices, faces, core)
    across, rise, depth = coordinates(vertices)
    across = across - middle

    edges = np.unique(np.sort(faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1), axis=0)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=len(vertices)), 1)[:, None]
    free = _smoothstep((arm_distance(vertices) - 0.045) / 0.025)  # arms never move
    front = _smoothstep((depth - behind) / 0.04) * free

    # 1. Flatten whatever the model predicted there, back to the ribcage.
    footprint = front * np.exp(
        -(((np.abs(across) - apart) / (half * 1.15)) ** 4
          + (rise / np.where(rise > 0, 0.09, 0.075)) ** 4)
    )
    wall = vertices.copy()
    for _ in range(80):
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
        direction = axis + side * shape["outward"] * lateral
        direction /= np.linalg.norm(direction)
        offset = (
            np.outer(share * shape["projection"], direction)
            - np.outer(share ** 2 * shape["drop"], up)
        )
        # The two footprints barely touch: adding them keeps the middle continuous.
        reached = np.maximum(reached, share)
        move += offset

    result = wall + move
    # Relax facets and the crease where the two sides meet, without losing volume.
    soften = (footprint > 0.05) | (reached > 0)
    weight = np.where(soften, free, 0.0)[:, None]
    for _ in range(14):
        for step in (0.55, -0.57):
            result += step * weight * (_neighbour_mean(result, edges, degree) - result)
    return result, faces
