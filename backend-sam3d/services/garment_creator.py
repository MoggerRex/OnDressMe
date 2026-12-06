"""Make a garment from its photos: measures -> sewing patterns -> 3D mesh.

1. DINOv2 + GrabCut cut the garment out of the front photo (`garment_mask`).
2. A parametric flat pattern is adjusted until its outline matches that cut-out,
   and every measure is rounded to whole centimetres for the chosen size.
3. The pieces become a mesh shaped like an uploaded model (each piece a UV
   island, seams sharing positions), so the existing cutting, sewing and photo
   texturing work on it unchanged.

Coordinates of a pattern are the garment laid flat: x to the wearer's left,
y up from the hem, centimetres.
"""
from __future__ import annotations

import cv2
import numpy as np
import trimesh

UPPER = ("tshirt", "tank", "longsleeve", "jacket")
LOWER = ("pants", "shorts")
SKIRT = "skirt"  # hangs from the waist over both legs: its own cut and sewing (services/skirt.py)
GARMENT_TYPES = UPPER + LOWER + (SKIRT,)
# The one measure taken from the size; the photo gives the others in proportion.
SIZES = {
    "S": {"chest": 48, "waist": 38},
    "M": {"chest": 52, "waist": 42},
    "L": {"chest": 56, "waist": 46},
    "XL": {"chest": 60, "waist": 50},
}
# Usual measures of a size M (cm). "angle": degrees the sleeve leaves the vertical.
STANDARD = {
    # A short sleeve is the long-sleeve block cut off at "sleeve" cm.
    "tshirt": {"chest": 52, "length": 70, "hem": 50, "shoulder": 44, "armhole": 24,
               "neck": 19, "sleeve": 22, "angle": 35},
    "longsleeve": {"chest": 52, "length": 70, "hem": 50, "shoulder": 44, "armhole": 24,
                   "neck": 19, "sleeve": 60, "cuff": 11, "angle": 35},
    # A jacket is the long-sleeve block, bigger, with the front cut at the zipper.
    "jacket": {"chest": 56, "length": 64, "hem": 53, "shoulder": 47, "armhole": 26,
               "neck": 14, "sleeve": 62, "cuff": 11, "angle": 35},
    "tank": {"chest": 50, "length": 68, "hem": 50, "shoulder": 34, "armhole": 26, "neck": 20},
    "pants": {"waist": 42, "hip": 52, "rise": 28, "length": 100, "hem": 19},
    "shorts": {"waist": 42, "hip": 52, "rise": 28, "length": 48, "hem": 27},
    "skirt": {"waist": 42, "length": 45, "hem": 55},
}
# What the photo may change, with limits relative to the standard value.
FITTED = {
    "length": (0.75, 1.35), "hem": (0.7, 1.35), "shoulder": (0.75, 1.2), "armhole": (0.75, 1.25),
    "sleeve": (0.5, 1.4), "cuff": (0.65, 1.45), "angle": (0.5, 1.8), "hip": (0.85, 1.25),
    "rise": (0.75, 1.3),
}
LABELS = {
    "chest": "Ancho de pecho", "length": "Largo", "hem": "Ancho del bajo", "shoulder": "Hombros",
    "armhole": "Sisa", "neck": "Escote", "sleeve": "Largo de manga", "cuff": "Puño",
    "angle": "Caída de manga (°)", "waist": "Cintura", "hip": "Cadera", "rise": "Tiro",
    "puff": "Abombado (%)", "slope": "Caída de hombro", "thigh": "Muslo", "knee": "Rodilla", "calf": "Pantorrilla",
    "style": "Corte", "flare": "Vuelo del bajo (%)",
}
FLAT_TO_3D = 0.772  # a tube of flat width W is 0.772 W wide when worn (ellipse 1 : 0.6)
DEPTH = 0.232  # half depth of that tube per cm of flat width
SPACING = 2.0  # cm between mesh vertices
SHOULDER_SLOPE = 4.0
FRONT_NECK_DROP, BACK_NECK_DROP = {"tshirt": 8, "longsleeve": 8, "tank": 11, "jacket": 3}, 2.5


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


class _Piece:
    """A grid of flat points (rows x columns) with the depth each one gets."""

    def __init__(self, flat: np.ndarray, depth: np.ndarray, pattern: np.ndarray | None = None,
                 worn: np.ndarray | None = None, keep: np.ndarray | None = None,
                 outline: np.ndarray | None = None, flip: bool | None = None):
        self.flip = flip  # set: the faces point out of the garment this way, whatever the flat shape says
        self.flat, self.depth = flat, depth
        self.pattern = flat if pattern is None else pattern  # its 2D cutting shape
        self.worn = flat * [FLAT_TO_3D, 1.0] if worn is None else worn  # x, y in 3D
        self.keep = keep  # which grid points exist (None: all of them)
        self._outline = outline

    def outline(self, grid: np.ndarray) -> np.ndarray:
        """Closed ring around the piece, in the coordinates of `grid`."""
        if self._outline is not None:
            return self._outline
        return np.concatenate([grid[0], grid[1:, -1], grid[-1, -2::-1], grid[-2::-1, 0]])

    def faces(self, flip: bool) -> np.ndarray:
        rows, cols = self.flat.shape[:2]
        index = np.arange(rows * cols).reshape(rows, cols)
        a, b = index[:-1, :-1].ravel(), index[:-1, 1:].ravel()
        c, d = index[1:, :-1].ravel(), index[1:, 1:].ravel()
        faces = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
        if self.keep is not None:
            faces = faces[self.keep.ravel()[faces].all(axis=1)]
        return faces[:, ::-1] if flip else faces


def _torso(kind: str, m: dict, back: bool):
    """Front or back panel of a top; also its armhole edges (flat points, depth)."""
    half_chest, half_hem, half_shoulder = m["chest"] / 2, m["hem"] / 2, m["shoulder"] / 2
    height, neck = float(m["length"]), m["neck"] / 2
    armpit = height - m["armhole"]
    drop = BACK_NECK_DROP if back else FRONT_NECK_DROP[kind]
    slope = m.get("slope", SHOULDER_SLOPE)
    columns = int(round(m["chest"] / SPACING)) | 1
    u = np.linspace(-1, 1, columns)
    lower = np.linspace(0, 1, int(round(armpit / SPACING)) + 1)
    upper = np.linspace(0, 1, int(round(m["armhole"] / SPACING)) + 1)

    top_x = u * half_shoulder
    top = height - slope * np.clip((np.abs(top_x) - neck) / (half_shoulder - neck), 0, 1)
    top -= drop * np.clip(1 - (top_x / neck) ** 2, 0, 1)

    # Below the armpit: from the hem width to the chest width.
    low_y = np.repeat((lower * armpit)[:, None], columns, axis=1)
    low_half = half_hem + (half_chest - half_hem) * lower
    low_x = u[None, :] * low_half[:, None]
    low_depth = DEPTH * 2 * low_half[:, None] * np.cos(u[None, :] * np.pi / 2)

    # Above it: the armhole curves in to the shoulder tip.
    t = upper[1:]
    up_half = half_shoulder + (half_chest - half_shoulder) * (1 - t) ** 2.5
    up_x = u[None, :] * up_half[:, None]
    up_y = armpit + t[:, None] * (top[None, :] - armpit)
    # The edge stays short of the side, which leaves the armhole open.
    angle = np.pi / 2 - 0.6 * np.sin(np.pi * t)
    up_depth = DEPTH * m["chest"] * np.cos(u[None, :] * angle[:, None])
    # Front and back meet along the shoulders, not across the neckline.
    open_neck = np.clip(1 - (top_x / neck) ** 2, 0, 1)
    up_depth *= 1 - _smooth((t[:, None] - 0.75) / 0.25) * (1 - open_neck[None, :])

    flat = np.concatenate([np.stack([low_x, low_y], -1), np.stack([up_x, up_y], -1)])
    depth = np.concatenate([low_depth, up_depth])
    depth[:, [0, -1]] = np.where(np.arange(len(depth))[:, None] < len(lower), 0.0, depth[:, [0, -1]])
    depth[-1] = np.where(np.abs(top_x) < neck, depth[-1], 0.0)
    edges = {side: (flat[len(lower) - 1 :, col], np.abs(depth[len(lower) - 1 :, col]))
             for side, col in (("left", -1), ("right", 0))}
    return _Piece(flat, -depth if back else depth), edges


def _sleeve(m: dict, edge, side: str):
    """Front and back halves of one sleeve, sharing its top and underarm lines."""
    sign = 1.0 if side == "left" else -1.0
    armhole, depth = edge  # from the underarm up to the shoulder tip
    shoulder_tip = armhole[-1]
    angle = np.radians(m["angle"])
    along = np.array([sign * np.sin(angle), -np.cos(angle)])
    across = np.array([-sign * np.cos(angle), -np.sin(angle)])  # towards the underarm
    cuff_top = shoulder_tip + along * m["sleeve"]
    cuff_bottom = cuff_top + across * m["cuff"]
    p = np.linspace(0, 1, len(armhole))
    cuff = cuff_bottom + (cuff_top - cuff_bottom) * p[:, None]
    q = np.linspace(0, 1, int(round(m["sleeve"] / SPACING)) + 1)
    flat = armhole[None] + q[:, None, None] * (cuff - armhole)[None]
    flat = np.swapaxes(flat, 0, 1)  # rows: around, columns: along
    # Worn, a sleeve is a round tube (the arm must fit inside): flat width W
    # all around is a circle of radius W / pi. It starts as the armhole's loop.
    width = np.linalg.norm(cuff_top - cuff_bottom)
    root = np.linalg.norm(armhole[-1] - armhole[0])
    radius = (root + (width - root) * q) / np.pi
    centres = (armhole[0] + armhole[-1]) / 2 + q[:, None] * (
        (cuff_top + cuff_bottom) / 2 - (armhole[0] + armhole[-1]) / 2
    )
    tube = centres[None] * [FLAT_TO_3D, 1.0] + (np.cos(np.pi * p)[:, None] * radius[None])[..., None] * across
    blend = _smooth(q * 2.5)
    worn = flat * [FLAT_TO_3D, 1.0] * (1 - blend[None, :, None]) + tube * blend[None, :, None]
    thickness = depth[:, None] * (1 - blend) + np.sin(np.pi * p)[:, None] * radius[None] * blend
    thickness[[0, -1]] = 0.0
    thickness[:, 0] = depth
    worn[:, 0] = flat[:, 0] * [FLAT_TO_3D, 1.0]
    # The cut piece: unrolled, front half below the top line and back half above.
    x = q[None, :] * m["sleeve"]
    y = (p - 1)[:, None] * (root + (width - root) * q[None, :])
    offset = np.array([sign * (m["chest"] / 2 + 6), m["length"] - m["armhole"]])
    front = np.stack([sign * x * np.ones_like(y), y], -1) + offset
    return (
        _Piece(flat, thickness, front, worn),
        _Piece(flat, -thickness, front * [1, -1] + [0, 2 * offset[1]], worn),
    )


LEG_LEVELS = np.linspace(0.0, 1.0, 11)  # hem (0) to crotch (1)
SEAT_LEVELS = np.array([0.0, 0.35, 0.7, 1.0])  # crotch (0) to waist (1)


def leg_profile(mask: np.ndarray) -> dict | None:
    """The cut of pants laid out in a photo, in shares of their waist width.

    `inner` and `outer` are the distances from the centre line to the edges of a
    leg (both legs averaged), `seat` half the width above the crotch. None when
    the two legs cannot be told apart.
    """
    rows = np.flatnonzero(mask.any(axis=1))
    top, bottom = rows[0], rows[-1]
    height = bottom - top
    columns = np.flatnonzero(mask.any(axis=0))
    centre = (columns[0] + columns[-1]) / 2

    def runs(y):
        found = np.flatnonzero(mask[int(y)])
        parts = np.split(found, np.flatnonzero(np.diff(found) > 2) + 1)
        return [(p[0], p[-1]) for p in parts if len(p) > 0.03 * len(columns)]

    split = [y for y in range(int(top + 0.15 * height), int(top + 0.7 * height))
             if len(runs(y)) >= 2 and all(len(runs(y + k)) >= 2 for k in (3, 8, 15))]
    if not split:
        return None
    crotch = split[0]
    waist_runs = runs(top + 0.03 * height)
    waist = float(waist_runs[-1][1] - waist_runs[0][0])
    # A slanted hem leaves only a corner of each leg in the lowest rows: the leg is
    # measured from the lowest row that its whole width reaches.
    lowest = np.where(mask.any(axis=0), mask.shape[0] - 1 - mask[::-1].argmax(axis=0), 0)
    hem = int(bottom - 0.02 * height)
    for side in (columns[columns < centre], columns[columns >= centre]):
        reach = side[lowest[side] > crotch + 0.5 * (bottom - crotch)]  # columns of the leg
        if len(reach) > 10:
            trim = len(reach) // 10  # rounded corners do not count
            hem = min(hem, int(lowest[reach[trim:-trim]].min()))
    inner, outer = [], []
    for t in LEG_LEVELS:
        y = np.clip(bottom - t * (bottom - crotch), crotch + 2, hem)
        found = runs(y)
        left = [r for r in found if (r[0] + r[1]) / 2 < centre]
        right = [r for r in found if (r[0] + r[1]) / 2 >= centre]
        if not left or not right:  # legs touching: split at the centre line
            inner.append(inner[-1] if inner else 0.0)
            outer.append((found[-1][1] - found[0][0]) / 2 if found else (outer[-1] if outer else waist / 2))
            continue
        inner.append(((centre - left[-1][1]) + (right[0][0] - centre)) / 2)
        outer.append(((centre - left[0][0]) + (right[-1][1] - centre)) / 2)
    seat = []
    for s in SEAT_LEVELS:
        found = runs(np.clip(crotch - s * (crotch - top), top + 0.03 * height, crotch - 2))
        seat.append((found[-1][1] - found[0][0]) / 2)
    return {
        "waist_px": waist,
        "length": float(height / waist),
        "rise": float((crotch - top) / height),
        "inner": [float(max(v, 0.0) / waist) for v in inner],
        "outer": [float(v / waist) for v in outer],
        "seat": [float(v / waist) for v in seat],
    }


WIDE_THIGH = 0.62  # width of one leg, in waist widths, from which a cut is roomy
SOFT_CURVE = 0.022  # outward bow (waist widths) that sets "holgado" apart from "recto"


def leg_style(profile: dict) -> str:
    """A word for the cut, from the widths of one leg."""
    outer = np.array(profile["outer"])
    widths = outer - np.array(profile["inner"])
    # How far the outside of the leg curves out of a straight hem-to-crotch line.
    curve = float((outer - np.interp(LEG_LEVELS, [0.0, 1.0], outer[[0, -1]])).max())
    thigh, middle, hem = widths[8], widths[2:8].max(), widths[:2].mean()
    if curve > 0.06 or middle > 1.07 * max(thigh, hem):
        return "abombado"
    if hem > 1.15 * widths[4]:
        return "acampanado"
    if thigh < 0.5:  # of the waist width
        return "ajustado"
    # Between straight and barrel: a wide leg that only curves a little.
    if thigh >= WIDE_THIGH and curve >= SOFT_CURVE and hem > 0.8 * thigh:
        return "holgado"
    return "recto" if hem > 0.8 * thigh else "entallado"


def _leg(m: dict, side: str, back: bool) -> _Piece:
    sign = 1.0 if side == "left" else -1.0
    length, rise = float(m["length"]), float(m["rise"])
    crotch = length - rise
    waist, hip, hem = m["waist"] / 2, m["hip"] / 2, float(m["hem"])
    hip_y = crotch + 0.4 * rise
    # The legs separate downwards: the inner edge moves out from the centre.
    inner_hem = max(1.0, (hip - hem) * 0.5)
    y = np.concatenate([
        np.linspace(0, crotch, int(round(crotch / SPACING)) + 1),
        np.linspace(crotch, length, int(round(rise / SPACING)) + 1)[1:],
    ])
    inner = np.where(y < crotch, inner_hem * (1 - y / crotch), 0.0)
    outer = np.interp(y, [0, crotch, hip_y, length], [inner_hem + hem, hip, hip, waist])
    shape = m.get("profile")
    if shape:  # the cut read from the photo, height by height
        below = y < crotch
        t = y / crotch
        inner = np.where(below, np.interp(t, LEG_LEVELS, shape["inner"]), 0.0)
        inner = np.where(below & (t > 0.9), inner * (1 - t) / 0.1, inner)  # legs meet at the crotch
        outer = np.where(
            below,
            np.interp(t, LEG_LEVELS, shape["outer"]),
            np.interp((y - crotch) / rise, SEAT_LEVELS, shape["seat"]),
        )
    u = np.linspace(0, 1, int(round(max(hip, np.max(outer - inner) * 2) / SPACING)) + 1)
    x = inner[:, None] + u[None, :] * (outer - inner)[:, None]
    # Above the crotch the inner edge moves forward (front) to meet the other leg.
    seam = 0.5 * _smooth((y - crotch) / (0.6 * rise))
    profile = np.sin(np.pi * (seam[:, None] + (1 - seam[:, None]) * u[None, :]))
    depth = DEPTH * (outer - inner)[:, None] * np.maximum(profile, 0.0)
    depth[:, -1] = 0.0
    depth[y <= crotch, 0] = 0.0
    flat = np.stack([sign * x, np.repeat(y[:, None], len(u), 1)], -1)
    return _Piece(flat, -depth if back else depth)


def short_block(m: dict) -> dict:
    """The long-sleeve measures a short-sleeve top of these measures is cut from."""
    long = STANDARD["longsleeve"]
    ratio = m["chest"] / long["chest"]
    return {**m, "sleeve": long["sleeve"] * ratio, "cuff": long["cuff"] * ratio, "angle": m["angle"]}


def short_columns(m: dict) -> int:
    """Rows of the long sleeve's mesh that a short sleeve keeps."""
    full = short_block(m)["sleeve"]
    total = int(round(full / SPACING))
    return int(np.clip(round(m["sleeve"] / full * total), 3, total))


COLLAR_LEAN = np.radians(65)  # a collar lies out and over: this far from the vertical


def _collar(m: dict, front: _Piece, back: _Piece, left: _Piece, right: _Piece, middle: int):
    """The collar: one strip sewn along the neckline, open at the front.

    Its first row is the neckline itself (the very points of the front halves and
    the back, so sewing joins them); every next row goes out and down from it.
    """
    height = float(m.get("collar", 0))
    if height <= 0:
        return None
    neck = m["neck"] / 2
    inside = np.flatnonzero(np.abs(front.flat[-1, :, 0]) < neck)  # columns across the neck
    first, last = int(inside[0]), int(inside[-1])
    if first < 1 or last + 1 >= front.flat.shape[1] or first > middle or last < middle:
        return None
    # From the zipper on the wearer's left, round the back, to the zipper on the right.
    top = (
        [(left, slice(0, last + 2 - middle))]
        + [(back, slice(last, first - 1, -1))]
        + [(right, slice(first - 1, middle + 1))]
    )
    flat = np.concatenate([piece.flat[-1, columns] for piece, columns in top])
    depth = np.concatenate([piece.depth[-1, columns] for piece, columns in top])
    worn = flat * [FLAT_TO_3D, 1.0]
    outward = np.stack([worn[:, 0], depth], 1) - [0.0, depth.mean()]  # (x, z) away from the neck's middle
    outward /= np.maximum(np.linalg.norm(outward, axis=1), 1e-9)[:, None]

    rows = max(2, int(round(height / SPACING)))
    share = np.linspace(0.0, 1.0, rows + 1)[:, None]
    reach = height * share
    x = worn[None, :, 0] + reach * np.sin(COLLAR_LEAN) * outward[None, :, 0]
    z = depth[None, :] + reach * np.sin(COLLAR_LEAN) * outward[None, :, 1]
    y = worn[None, :, 1] + reach * np.cos(COLLAR_LEAN) * np.ones_like(x)
    moved = np.stack([x, y], -1)
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(np.column_stack([worn[:, 0], depth]), axis=0), axis=1))])
    pattern = np.stack([np.broadcast_to(arc[None, :], x.shape), np.broadcast_to(height * share, x.shape)], -1)
    piece = _Piece(moved / [FLAT_TO_3D, 1.0], z, pattern, moved)

    # Faces point out of the collar: out and a little down, away from the neck.
    cut = piece.faces(False)
    points = np.column_stack([moved.reshape(-1, 2), z.ravel()])
    triangle = points[cut]
    normal = np.cross(triangle[:, 1] - triangle[:, 0], triangle[:, 2] - triangle[:, 0])
    away = np.stack([outward[:, 0], np.zeros(len(outward)), outward[:, 1]], 1)
    away = np.tile(away, (rows + 1, 1))[cut].mean(1) * np.cos(COLLAR_LEAN)
    away[:, 1] -= np.sin(COLLAR_LEAN)
    piece.flip = bool((normal * away).sum() < 0)
    return piece


def _jacket(m: dict) -> dict[str, _Piece]:
    """Front halves (cut at the zipper), back and sleeves of a jacket.

    `gap` (cm) pulls the two halves apart along the zipper line so the jacket
    can be worn open; with 0 they share their edge and are sewn shut.
    """
    gap = float(m.get("gap", 0.0))
    front, edges = _torso("jacket", m, back=False)
    back, _ = _torso("jacket", m, back=True)
    middle = front.flat.shape[1] // 2
    pieces = {}
    for name, columns, sign in (
        ("front_left", slice(middle, None), 1.0),  # the wearer's left is +x
        ("front_right", slice(0, middle + 1), -1.0),
    ):
        flat = front.flat[:, columns].copy()
        edge = np.abs(flat[:, -1 if sign > 0 else 0, 0])[:, None]
        # Biggest at the zipper, nothing at the side seam (which stays sewn).
        flat[..., 0] += sign * gap * (1 - np.abs(flat[..., 0]) / np.maximum(edge, 1e-9)) ** 2
        pieces[name] = _Piece(flat, front.depth[:, columns].copy())
    pieces["back"] = back
    for side in ("left", "right"):
        ahead, behind = _sleeve(m, edges[side], side)
        pieces[f"sleeve_{side}_front"], pieces[f"sleeve_{side}_back"] = ahead, behind
    collar = _collar(m, front, back, pieces["front_left"], pieces["front_right"], middle)
    if collar is not None:
        pieces["collar"] = collar
    return pieces


SKIRT_LEVELS = np.linspace(0.0, 1.0, 11)  # waist (0) to hem (1)
SKIRT_STYLES = ((0.97, "lápiz"), (1.12, "recta"), (1.6, "línea A"))  # hem / waist width up to which; then "con vuelo"


def skirt_profile(mask: np.ndarray) -> dict:
    """The cut of a skirt laid out in a photo: its width from the waist down, in waist widths.

    The lowest rows are the rounded or slanted hem (or its shadow), not the cut:
    below 85 % of the height the width carries on with the slope it had above.
    """
    rows = np.flatnonzero(mask.any(axis=1))
    top, bottom = rows[0], rows[-1]
    height = bottom - top

    def width(t):
        found = np.flatnonzero(mask[int(round(top + t * height))])
        return float(found[-1] - found[0]) if len(found) else 0.0

    measured = SKIRT_LEVELS <= 0.85
    widths = np.array([width(np.clip(t, 0.03, 0.85)) for t in SKIRT_LEVELS])
    slope = (width(0.85) - width(0.6)) / 0.25
    widths[~measured] = width(0.85) + slope * (SKIRT_LEVELS[~measured] - 0.85)
    waist = max(widths[0], 1.0)
    return {"length": float(height / waist), "widths": [float(max(w / waist, 0.6)) for w in widths]}


def skirt_style(profile: dict) -> str:
    flare = profile["widths"][-1] / profile["widths"][0]
    return next((name for limit, name in SKIRT_STYLES if flare < limit), "con vuelo")


def _skirt_panel(m: dict, back: bool) -> _Piece:
    """Front or back of a skirt: as wide as the photo at every height, sides sewn to the other panel."""
    length = float(m["length"])
    # Without a photo (the standard block): straight from the waistband to the hem.
    widths = np.array(m["profile"]["widths"] if "profile" in m else np.linspace(1, m["hem"] / m["waist"], len(SKIRT_LEVELS)))
    y = np.linspace(0.0, length, int(round(length / SPACING)) + 1)
    half = m["waist"] / 2 * np.interp(1 - y / length, SKIRT_LEVELS, widths)
    u = np.linspace(-1, 1, int(round(2 * half.max() / SPACING)) | 1)
    flat = np.stack([u[None, :] * half[:, None], np.repeat(y[:, None], len(u), 1)], -1)
    depth = DEPTH * 2 * half[:, None] * np.cos(u[None, :] * np.pi / 2)
    return _Piece(flat, -depth if back else depth)


def build_pieces(kind: str, m: dict) -> dict[str, _Piece]:
    if kind == SKIRT:
        return {"skirt_front": _skirt_panel(m, False), "skirt_back": _skirt_panel(m, True)}
    if kind in LOWER:
        return {
            f"pant_{face}_{side}": _leg(m, side, face == "back")
            for side in ("left", "right") for face in ("front", "back")
        }
    if kind == "jacket":
        return _jacket(m)
    if kind == "tshirt":
        pieces = build_pieces("longsleeve", short_block(m))
        columns = short_columns(m)
        for name, piece in pieces.items():
            if name.startswith("sleeve"):
                pieces[name] = _Piece(*(part[:, :columns + 1] for part in
                                        (piece.flat, piece.depth, piece.pattern, piece.worn)))
        return pieces
    front, edges = _torso(kind, m, back=False)
    back, back_edges = _torso(kind, m, back=True)
    pieces = {"front": front, "back": back}
    if "sleeve" in m:
        for side in ("left", "right"):
            ahead, behind = _sleeve(m, edges[side], side)
            pieces[f"sleeve_{side}_front"], pieces[f"sleeve_{side}_back"] = ahead, behind
    return pieces


def garment_glb(kind: str, m: dict) -> bytes:
    """The pieces as one mesh: a UV island per cut piece (sleeves: one each)."""
    vertices, faces, uv, _ = _assemble(kind, m)
    return export_glb(vertices, faces, uv)


def export_glb(vertices: np.ndarray, faces: np.ndarray, uv: np.ndarray) -> bytes:
    material = trimesh.visual.material.PBRMaterial(
        name="tela", baseColorFactor=[200, 200, 200, 255], doubleSided=True, metallicFactor=0.0
    )
    mesh = trimesh.Trimesh(
        vertices, faces, visual=trimesh.visual.TextureVisuals(uv=uv, material=material), process=False
    )
    return bytes(trimesh.Scene({"prenda": mesh}).export(file_type="glb"))


def short_sleeve_faces(m: dict, sleeve: float) -> np.ndarray:
    """Which faces of the long-sleeve mesh `m` are left after cutting at `sleeve` cm."""
    columns = int(np.clip(round(sleeve / SPACING), 3, int(round(m["sleeve"] / SPACING))))
    return _assemble("longsleeve", m, columns)[3]


def _assemble(kind: str, m: dict, sleeve_columns: int | None = None):
    """(vertices, faces, uv, faces within `sleeve_columns` of each sleeve's root)."""
    pieces = build_pieces(kind, m)
    groups: dict[str, list[str]] = {}
    for name in pieces:
        groups.setdefault(name.rsplit("_", 1)[0] if name.startswith("sleeve") else name, []).append(name)

    vertices, faces, uvs, within, offset = [], [], [], [], 0
    for column, members in enumerate(groups.values()):
        points, patterns, island, near, count = [], [], [], [], 0
        for name in members:
            piece = pieces[name]
            flat = piece.flat.reshape(-1, 2)
            points.append(np.column_stack([piece.worn.reshape(-1, 2), piece.depth.ravel()]))
            patterns.append(piece.pattern.reshape(-1, 2))
            # Outwards: front faces towards +z, back faces towards -z.
            cut = piece.faces(False)
            a, b, c = (flat[cut[:, i]] for i in range(3))
            signed = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
            turned = (signed.sum() < 0) != ("back" in name) if piece.flip is None else piece.flip
            island.append((cut[:, ::-1] if turned else cut) + count)
            along = (cut % piece.flat.shape[1]).max(axis=1)  # grid column of each face
            limit = sleeve_columns if name.startswith("sleeve") else None
            near.append(np.ones(len(cut), bool) if limit is None else along <= limit)
            count += len(flat)
        points, patterns = np.concatenate(points), np.concatenate(patterns)
        island = np.concatenate(island)
        if len(members) == 2:  # one sleeve piece: its top line is not cut
            half = len(points) // 2
            rows, cols = pieces[members[0]].flat.shape[:2]
            top = np.arange((rows - 1) * cols, rows * cols)
            island = np.where(np.isin(island, top + half), island - half, island)
        low, size = patterns.min(0), np.ptp(patterns, axis=0).max()
        uv = (patterns - low) / max(size, 1e-9)
        uvs.append((uv * 0.9 + 0.05 + [column, 0]) / [len(groups), 1])
        used, island = np.unique(island, return_inverse=True)
        vertices.append(points[used])
        uvs[-1] = uvs[-1][used]
        faces.append(island.reshape(-1, 3) + offset)
        within.append(np.concatenate(near))
        offset += len(used)

    vertices = np.concatenate(vertices) / 100.0
    faces = np.concatenate(faces)
    # Points that coincide on a closed edge make slivers: drop those triangles.
    triangles = vertices[faces]
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
    keep = area > 1e-10
    return vertices, faces[keep], np.concatenate(uvs), np.concatenate(within)[keep]


def silhouette(kind: str, m: dict, height: int = 240) -> np.ndarray:
    """Outline of the garment laid flat, as a cropped boolean image."""
    pieces = build_pieces(kind, m)
    shapes = []
    for name, piece in pieces.items():
        if "back" in name:
            continue
        shapes.append(piece.outline(piece.flat))
    everything = np.concatenate(shapes)
    low, high = everything.min(0), everything.max(0)
    scale = (height - 1) / (high[1] - low[1])
    image = np.zeros((height, int((high[0] - low[0]) * scale) + 2), np.uint8)
    for shape in shapes:
        pixels = np.column_stack([(shape[:, 0] - low[0]) * scale, (high[1] - shape[:, 1]) * scale])
        cv2.fillPoly(image, [np.round(pixels).astype(np.int32)], 1)
    return cv2.morphologyEx(image, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)


def _cropped(mask: np.ndarray, height: int = 240) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    crop = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1].astype(np.uint8)
    width = max(2, int(round(crop.shape[1] * height / crop.shape[0])))
    return cv2.resize(crop, (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    """Intersection over union of two silhouettes of equal height, centred."""
    width = max(a.shape[1], b.shape[1])
    pad = lambda m: np.pad(m, ((0, 0), ((width - m.shape[1]) // 2, width - m.shape[1] - (width - m.shape[1]) // 2)))
    a, b = pad(a), pad(b)
    return float((a & b).sum() / max((a | b).sum(), 1))


def _from_profile(kind: str, profile: dict, waist: int) -> dict:
    """Whole-centimetre pants measures that carry the photo's outline."""
    # The usual length of the type; shorts and long pants keep their own scale.
    length = STANDARD[kind]["length"] * waist / STANDARD[kind]["waist"]
    length = int(round(np.clip(profile["length"] * waist, 0.75 * length, 1.45 * length)))
    rise = int(round(np.clip(profile["rise"] * length, 0.2 * waist / 0.42, 0.9 * length)))
    cm = lambda values: [float(round(v * waist)) for v in values]
    outer, inner = cm(profile["outer"]), cm(profile["inner"])
    inner = [max(1.0, v) for v in inner]
    outer = [max(o, i + 6.0) for o, i in zip(outer, inner)]
    seat = cm(profile["seat"])
    seat[-1] = waist / 2
    width = lambda level: int(round(outer[level] - inner[level]))
    return {
        "waist": waist, "hip": int(round(max(seat) * 2)), "rise": rise, "length": length,
        "thigh": width(8), "knee": width(5), "calf": width(2), "hem": width(0),
        # Shorts are too short a leg to tell a soft curve from the hem's slant.
        "style": "recto" if kind == "shorts" and leg_style(profile) == "holgado" else leg_style(profile),
        "profile": {"inner": inner, "outer": outer, "seat": seat},
    }


def collar_height(mask: np.ndarray, length: float) -> int:
    """Height (cm) of the collar of a jacket laid flat, or 0 when it has none.

    The collar is what rises above the shoulder line at the middle of the cut-out:
    the top of the garment in the columns of the neck against that in the columns
    of the shoulders. The scale comes from the body, hem to shoulder, whose length
    in cm is known.
    """
    ys, xs = np.nonzero(mask)
    left, right = xs.min(), xs.max()
    box, middle, bottom = right - left, (left + right) / 2, ys.max()

    def tops(low, high):  # first garment row of the columns that far from the middle
        columns = np.flatnonzero(np.abs(np.arange(mask.shape[1]) - middle) <= high * box)
        columns = columns[np.abs(columns - middle) >= low * box]
        columns = columns[mask[:, columns].any(axis=0)]
        return np.argmax(mask[:, columns], axis=0) if len(columns) else np.array([bottom])

    collar_top = tops(0.0, 0.06).min()
    shoulder = float(np.median(tops(0.13, 0.17)))
    scale = (bottom - shoulder) / max(length - SHOULDER_SLOPE, 1.0)  # pixels per cm
    rise = (shoulder - collar_top) / max(scale, 1e-9)
    return 0 if rise < 2.5 else int(round(np.clip(0.8 * rise, 4.0, 9.0)))  # the flaps lie up in a photo; worn they fold over


def measure_from_photo(kind: str, mask: np.ndarray, size: str = "M") -> tuple[dict, float]:
    """Whole-centimetre measures whose pattern best matches the cut-out garment."""
    standard = STANDARD[kind]
    if kind == SKIRT:
        profile = skirt_profile(mask)
        waist = SIZES[size]["waist"]
        widths = profile["widths"]
        measures = {
            "waist": waist, "length": int(round(np.clip(profile["length"], 0.4, 2.6) * waist)),
            "hem": int(round(widths[-1] * waist)), "flare": int(round(100 * (widths[-1] / widths[0] - 1))),
            "style": skirt_style(profile), "profile": profile,
        }
        return measures, _overlap(silhouette(kind, measures), _cropped(mask))
    base = "waist" if kind in LOWER else "chest"
    ratio = SIZES[size][base] / STANDARD[kind][base]
    profile = leg_profile(mask) if kind in LOWER else None
    if profile is not None:
        measures = _from_profile(kind, profile, SIZES[size]["waist"])
        return measures, _overlap(silhouette(kind, measures), _cropped(mask))
    start = {k: (v if k == "angle" else v * ratio) for k, v in standard.items()}
    target = _cropped(mask)
    fitted = [name for name in standard if name in FITTED]

    def clean(values):
        values = dict(values)
        for name in fitted:
            low, high = FITTED[name]
            values[name] = float(np.clip(values[name], low * start[name], high * start[name]))
        if "shoulder" in values:  # a shoulder is wider than the neck, not than the chest
            values["shoulder"] = float(np.clip(values["shoulder"], values["neck"] + 6, values["chest"] - 2))
        if "sleeve" in values:  # the cuff stays above the hem
            reach = (values["length"] - 12) / max(np.cos(np.radians(values["angle"])), 0.2)
            values["sleeve"] = min(values["sleeve"], reach)
        return values

    score = lambda values: _overlap(silhouette(kind, values), target)
    best = clean(start)
    best_score = score(best)
    # The length changes the whole proportion: look for it first, or the search
    # settles on widening other parts instead.
    for factor in np.linspace(*FITTED["length"], 25):
        trial = clean({**start, "length": factor * start["length"]})
        value = score(trial)
        if value > best_score:
            best, best_score = trial, value
    for step in (0.16, 0.08, 0.04, 0.02, 0.01):
        improved = True
        while improved:
            improved = False
            for name in fitted:
                for direction in (1, -1):
                    trial = clean({**best, name: best[name] * (1 + direction * step)})
                    value = score(trial)
                    if value > best_score + 1e-4:
                        best, best_score, improved = trial, value, True
                        break
    if kind in UPPER:
        # Standard block of the size, in whole centimetres; the photo gives the
        # length. (Cloth sewing is too sensitive to change a top's shape freely.)
        # Product photos make tops look long and narrow (they are not laid flat),
        # so the length only moves within what shirts really measure.
        longer = float(np.clip(best["length"] / start["length"], 0.9, 1.06))
        sleeve = best.get("sleeve")
        best = {**start, "length": start["length"] * longer}
        if kind == "tshirt":  # cutting a sleeve shorter or longer sews the same
            best["sleeve"] = float(np.clip(sleeve, 0.7 * start["sleeve"], 1.5 * start["sleeve"]))
        if kind == "jacket":
            best["collar"] = collar_height(mask, best["length"])
        best_score = score(best)
    return {k: int(round(v)) for k, v in best.items()}, best_score


def mesh_measures(kind: str, m: dict) -> dict:
    """What the 3D mesh is built from: for tops, the block that was tested."""
    if kind == "jacket":  # the block of the size, with the collar the photo shows
        return {**STANDARD[kind], "collar": m.get("collar", 0)}
    return dict(STANDARD[kind]) if kind in UPPER else m


def pattern_report(kind: str, m: dict) -> list[dict]:
    """Every cut piece with its size and 2D outline (cm), for the panel."""
    report = []
    for name, piece in build_pieces(kind, m).items():
        ring = piece.outline(piece.pattern)
        size = np.ptp(ring, axis=0)
        report.append({
            "id": name,
            "width_cm": int(round(size[0])),
            "height_cm": int(round(size[1])),
            "outline": np.round(np.concatenate([ring[:-1], ring[1:]], axis=1), 1).tolist(),
        })
    return report


def length_edits(kind: str, m: dict) -> dict:
    """The fitting stretches every garment to the same span; keep this one's length."""
    standard = STANDARD[kind]
    base = "waist" if kind in LOWER else "chest"
    if kind in ("pants", SKIRT):
        return {}
    factor = (m["length"] / m[base]) / (standard["length"] / standard[base])
    factor = float(np.clip(round(factor, 2), 0.75, 1.35))
    names = (("front_left", "front_right", "back") if kind == "jacket" else ("front", "back")) if kind in UPPER else (
        "pant_front_left", "pant_front_right", "pant_back_left", "pant_back_right"
    )
    return {} if abs(factor - 1) < 0.03 else {name: {"width": 1.0, "length": factor} for name in names}
