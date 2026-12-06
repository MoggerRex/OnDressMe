"""Hang a skirt made from its photos on the avatar (cloth simulation in Blender).

Like the pants, the photo gives the cut: how wide the skirt is at every height,
from the waistband down to the hem (`garment_creator.skirt_profile`). Here the
two panels become one tube around the hips and legs:

- the waistband is the avatar's waist plus the ease of the fit;
- every lower row widens as much as the photo widens, and never less than the
  hips and legs need (where the hips push it out, it keeps flaring from there);
- the rows are spaced by the real length of the cloth (a flared row is farther
  out, so it hangs a little higher than a straight one);
- the waistband is held and Blender lets the rest fall: the flare droops into
  folds over the legs, as fabric does.
"""
from __future__ import annotations

import re

import numpy as np
from scipy.spatial import ConvexHull

from services.blender_simulator import _find_blender
from services.body_volume import BodyVolume
from services.garment_creator import SKIRT_LEVELS
from services.garment_pipeline import _body_pants_profile
from services.patterns.analyzer import weld_ids
from services.patterns.sewing import _run_blender, _smooth
from services.patterns.sewing_lower import LowerBody

# Ease in metres of girth: at the waistband and from the hips down.
EASE = {
    "tight": {"waist": 0.005, "hip": 0.02},
    "regular": {"waist": 0.015, "hip": 0.045},
    "loose": {"waist": 0.03, "hip": 0.09},
}
MARGIN = 0.006  # metres the cloth starts outside the body
ANGLES = 240  # directions in which a body section is measured
# A skirt is woven cloth (wool, denim): it bends more stiffly than a T-shirt's knit
# (0.15), so a flared cut keeps some of its shape instead of clinging to the legs.
BENDING = 0.6
MIN_LENGTH = 0.15  # metres
TYPICAL_HEIGHT = 1.68  # metres: a skirt's length in cm is for someone this tall


def _section(body: LowerBody, y: float):
    """(centre (x, z), distance to the body's outline in each direction) around both legs."""
    slab = body.torso_slab(y)
    points = slab[:, [0, 2]]
    if len(points) < 20:
        return None
    hull = points[ConvexHull(points).vertices]
    centre = hull.mean(0)
    phi = np.linspace(-np.pi / 2, 3 * np.pi / 2, ANGLES, endpoint=False)  # from the right side, round the front
    direction = np.stack([np.sin(phi), np.cos(phi)], 1)
    a, b = hull, np.roll(hull, -1, axis=0)
    edge = b - a
    cross = lambda p, q: p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
    denominator = cross(direction[:, None], edge[None])
    with np.errstate(divide="ignore", invalid="ignore"):
        t = cross((a - centre)[None], edge[None]) / denominator
        s = cross((a - centre)[None], direction[:, None]) / denominator
    t = np.where((s >= -1e-9) & (s <= 1 + 1e-9) & (t > 0), t, np.inf)
    return centre, t.min(1), direction


def _ring(section, girth: float):
    """Points of a closed ring round the section, `girth` long, never closer to the body than MARGIN."""
    centre, radius, direction = section

    def ring(scale):
        return centre + (radius * scale + MARGIN)[:, None] * direction

    def length(points):
        return float(np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1).sum())

    scale = 1.0
    for _ in range(3):
        scale *= max(girth, 1e-6) / length(ring(scale))
    return ring(max(scale, 1.0))


def _along(ring: np.ndarray, share: np.ndarray) -> np.ndarray:
    """Points at these shares of the ring's length (0: the right side, 0.25 the front, 0.5 the left)."""
    closed = np.vstack([ring, ring[:1]])
    run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))])
    where = (share % 1.0) * run[-1]
    return np.stack([np.interp(where, run, closed[:, k]) for k in (0, 1)], 1)


def _perimeter(section) -> float:
    centre, radius, direction = section
    points = centre + radius[:, None] * direction
    return float(np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1).sum())


def sew_skirt(flat: np.ndarray, faces: np.ndarray, body_mesh, landmarks: dict, measures: dict,
              fit: str = "regular") -> tuple[np.ndarray, dict]:
    """Final positions of the flat skirt's vertices (`garment_glb("skirt")`, metres) on the avatar."""
    ease = EASE[fit]
    profile = _body_pants_profile(np.asarray(body_mesh.vertices), landmarks, hem="knee")
    waist_y = float(profile.body_min_y + profile.body_height * profile.waist_fraction)
    body = LowerBody(body_mesh, landmarks, waist_y, waist_y - 0.3)
    floor = float(np.asarray(body_mesh.vertices)[:, 1].min())

    # One welded tube: the side seams are shared points, nothing to sew.
    weld = weld_ids(flat)
    count = int(weld.max()) + 1
    points = np.stack([np.bincount(weld, weights=flat[:, k], minlength=count) for k in range(3)], 1)
    points /= np.bincount(weld, minlength=count)[:, None]
    tube = weld[faces]
    tube = tube[(tube[:, 0] != tube[:, 1]) & (tube[:, 1] != tube[:, 2]) & (tube[:, 0] != tube[:, 2])]

    # Where each point goes round the waist (share of the girth) and how far down (0 waist, 1 hem).
    heights = np.round(points[:, 1], 5)
    rows = np.unique(heights)[::-1]  # top first
    level = (rows[0] - heights) / max(rows[0] - rows[-1], 1e-9)
    reach = np.zeros(count)
    for row in rows:
        on = heights == row
        reach[on] = np.abs(points[on, 0]).max()
    u = np.clip(points[:, 0] / np.maximum(reach, 1e-9), -1, 1)
    share = np.where(points[:, 2] < -1e-6, 0.5 + (1 - u) / 4, (u + 1) / 4)

    widths = np.array(measures["profile"]["widths"])
    flare = lambda t: float(np.interp(t, SKIRT_LEVELS, widths) / widths[0])
    top = _section(body, waist_y)
    if top is None:
        raise RuntimeError("No se pudo medir la cintura del maniquí para la falda.")
    waist_girth = _perimeter(top) + ease["waist"]
    # The length is the garment's own (cm of the size), a little longer on a taller avatar.
    tall = float(np.clip(body.height / TYPICAL_HEIGHT, 0.85, 1.15))
    length = float(np.clip(measures["length"] / 100 * tall, MIN_LENGTH, waist_y - floor - 0.03))

    start = np.zeros((count, 3))
    y, previous, pushed = waist_y, None, 1.0
    step_shares = np.diff(np.concatenate([[0.0], (rows[0] - rows) / max(rows[0] - rows[-1], 1e-9)]))
    for row, step in zip(rows, step_shares):
        t = (rows[0] - row) / max(rows[0] - rows[-1], 1e-9)
        down = step * length if previous is not None else 0.0
        here = max(y - down, floor + 0.01)
        for _ in range(2 if previous is not None else 1):  # the cloth between two rows is `down` long, along the slant
            section = _section(body, here) or top
            need = _perimeter(section) + ease["waist"] + (ease["hip"] - ease["waist"]) * min(t / 0.25, 1.0)
            girth = waist_girth * flare(t)
            # Where the hips push the skirt out, it carries on flaring from that girth.
            scale = max(pushed, need / girth)
            girth = max(girth * scale, need)
            if previous is not None:
                spread = (girth - previous) / (2 * np.pi)
                here = max(y - np.sqrt(max(down**2 - spread**2, (0.35 * down) ** 2)), floor + 0.01)
        pushed = scale
        y, previous = here, girth
        on = heights == row
        ring = _ring(section, girth)
        around = _along(ring, share[on])
        start[on] = np.column_stack([around[:, 0], np.full(on.sum(), here), around[:, 1]])

    volume = BodyVolume(body.collision.vertices, body.collision.faces, close_gaps=False)
    start, _ = volume.push_out(start, margin=MARGIN, tolerance=0.0)
    pins = np.flatnonzero(heights == rows[0])
    vertices = np.asarray(body.collision.vertices, dtype=np.float64)
    final, output = _run_blender(
        _find_blender(), None, start=start, rest=start, faces=tube, sew=np.zeros((0, 2), int),
        body_open=vertices, body_vertices=vertices, body_faces=np.asarray(body.collision.faces),
        pins=pins, bending=np.float64(BENDING),
    )
    final = _smooth(final, tube, rounds=3)
    final[pins] = start[pins]
    final, lifted = volume.push_out(final, margin=0.003, tolerance=0.001, max_push=0.03)
    report = {"vertices_lifted": int(lifted), "waist_pins": int(len(pins)), "length_m": round(length, 3)}
    match = re.search(r"PENETRATION_TRIANGLE_PAIRS=(\d+)", output)
    report["penetration_triangle_pairs"] = int(match.group(1)) if match else 0
    return final[weld], report
