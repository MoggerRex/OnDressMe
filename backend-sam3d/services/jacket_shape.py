"""How roomy a jacket is cut, read from its photo (a bomber balloons, a biker jacket less).

The volume is not added after the sewing: the pieces are cut roomier
(`patterns.sewing.add_volume`) and the sewing lets the extra cloth drape and
fold. The photo gives how much wider the body is than its hem band, and how
much narrower the cuff is than the sleeve. Used only by jackets created from photos.
"""
from __future__ import annotations

import cv2
import numpy as np

STRAIGHT, BALLOON = 1.03, 1.2  # body / hem width ratios of a straight and a fully ballooned jacket
TORSO_VOLUME = (0.05, 0.15)  # extra girth share of the body: straight, ballooned
SLEEVE_VOLUME = (0.04, 0.12)  # the same for the sleeves
LOOSE_CUFF = 0.9  # cuff / sleeve width in the photo of a cuff that is not tightened
TIGHTEST_CUFF = 0.75  # the cuff is never cut narrower than this share


def _torso_widths(mask: np.ndarray) -> np.ndarray:
    """Width of the body of the jacket (without the sleeves), from the hem upwards."""
    rows = np.flatnonzero(mask.any(axis=1))
    centre = int(np.median(np.flatnonzero(mask[rows[-1] - max(2, len(rows) // 50)])))
    widths = []
    for row in rows[::-1]:
        line = mask[row]
        if not line[centre]:
            widths.append(0)
            continue
        left = centre - np.argmin(line[centre::-1]) if not line[: centre + 1].all() else 0
        right = centre + np.argmin(line[centre:]) if not line[centre:].all() else len(line)
        widths.append(right - left)
    widths = np.array(widths, dtype=float)
    # From where the hem band is whole (corners are rounded, the zipper may part).
    quarter = max(5, len(widths) // 4)
    first = next((k for k in range(len(widths)) if widths[k] >= 0.8 * np.median(widths[k : k + quarter])), 0)
    widths = widths[first:]
    # Up to the armpits: there the sleeves join and the width jumps.
    start = max(3, len(widths) // 20)
    for k in range(start, len(widths)):
        if widths[k] > 1.3 * np.median(widths[max(0, k - start) : k]):
            return widths[:k]
    return widths


def puff_from_photo(mask: np.ndarray) -> float:
    """0 (a straight jacket) .. 1 (a balloon): how much the body widens above its hem."""
    widths = _torso_widths(mask)
    if len(widths) < 20:
        return 0.0
    count = len(widths)
    hem = np.median(widths[: max(int(0.08 * count), 1)])
    body = np.max(np.convolve(widths[int(0.2 * count) : int(0.85 * count)], np.ones(5) / 5, mode="valid"))
    return float(np.clip((body / max(hem, 1.0) - STRAIGHT) / (BALLOON - STRAIGHT), 0.0, 1.0))


def cuff_from_photo(mask: np.ndarray) -> float:
    """Width of the cuffs over the width of the sleeves (1: straight sleeves)."""
    rows = np.flatnonzero(mask.any(axis=1))
    bottom = mask[rows[-1] - max(2, len(rows) // 50)]
    hem = np.flatnonzero(bottom)
    left, right = hem.min(), hem.max()
    margin = max(2, int(0.02 * mask.shape[1]))
    depth = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
    ratios = []
    for edge, sign in ((left - margin, -1), (right + margin, 1)):
        ys, xs = np.nonzero(mask & ((np.arange(mask.shape[1]) - edge) * sign > 0)[None, :])
        if len(xs) < 100:
            continue
        reach = (xs - edge) * sign
        share = reach / reach.max()
        bins = np.minimum((share * 20).astype(int), 19)
        widths = np.array([2 * depth[ys[bins == k], xs[bins == k]].max() if (bins == k).any() else np.nan
                           for k in range(20)])
        sleeve, cuff = np.nanmedian(widths[6:12]), np.nanmedian(widths[17:19])
        if sleeve > 0 and np.isfinite(cuff):
            ratios.append(cuff / sleeve)
    return float(np.clip(np.mean(ratios), 0.3, 1.2)) if ratios else 1.0


def jacket_volume(puff: float, cuff: float) -> dict:
    """What `add_volume` takes, from the photo's puff (0..1) and cuff/sleeve ratio."""
    return {
        "torso": TORSO_VOLUME[0] + puff * (TORSO_VOLUME[1] - TORSO_VOLUME[0]),
        "sleeve": SLEEVE_VOLUME[0] + puff * (SLEEVE_VOLUME[1] - SLEEVE_VOLUME[0]),
        "cuff": float(np.clip(cuff / LOOSE_CUFF, TIGHTEST_CUFF, 1.0)),
    }


JACKET_LIFT = 0.012  # metres the upper body and shoulders stand off the body (tune slowly)
LIFT_RAMP = (0.45, 0.7)  # share of the jacket's height: no lift below, full lift above
NECK_CLEAR = (0.06, 0.1)  # metres from the neck axis: the neckline keeps its fit, full lift beyond


def lift_upper(final: np.ndarray, body_mesh, landmarks: dict, lift: float = JACKET_LIFT) -> np.ndarray:
    """The chest, shoulders and upper arms of the jacket set a little off the body.

    Each point moves along the body's normal at its nearest body point, fully
    above LIFT_RAMP and fading out towards the waist and towards the neck.
    """
    from scipy.spatial import cKDTree

    body = np.asarray(body_mesh.vertices)
    normals = np.asarray(body_mesh.vertex_normals)
    _, nearest = cKDTree(body).query(final)
    low, high = final[:, 1].min(), final[:, 1].max()
    height = (final[:, 1] - low) / max(high - low, 1e-6)
    up = np.clip((height - LIFT_RAMP[0]) / (LIFT_RAMP[1] - LIFT_RAMP[0]), 0, 1)
    neck = np.asarray(landmarks["neck"], float)
    around = np.linalg.norm(final[:, [0, 2]] - neck[[0, 2]], axis=1)
    clear = np.clip((around - NECK_CLEAR[0]) / (NECK_CLEAR[1] - NECK_CLEAR[0]), 0, 1)
    weight = up * up * (3 - 2 * up) * clear * clear * (3 - 2 * clear)
    return final + normals[nearest] * (lift * weight)[:, None]


HANG_TAPER = 0.25  # metres the front may come back in per metre it falls below the chest
HANG_COLUMN = 0.02  # metres: the cloth hangs from what is above it within this width
HANG_HALF = 0.16  # metres off the middle that still count as the front (not the arms)


def hang_front(final: np.ndarray, landmarks: dict) -> np.ndarray:
    """The front of the jacket falls from the chest instead of clinging under it.

    Cloth hangs from the most forward point above it: below the chest each point
    of the front is no further back than that, less HANG_TAPER per metre of fall.
    """
    neck = np.asarray(landmarks["neck"], float)
    front = np.flatnonzero((final[:, 2] > neck[2]) & (np.abs(final[:, 0] - neck[0]) < HANG_HALF))
    if len(front) < 10:
        return final
    x, y, z = final[front, 0], final[front, 1], final[front, 2]
    allowed = z.copy()
    for start in range(0, len(front), 1024):
        part = slice(start, start + 1024)
        above = (np.abs(x[part, None] - x[None]) < HANG_COLUMN) & (y[None] > y[part, None])
        reach = np.where(above, z[None] - HANG_TAPER * (y[None] - y[part, None]), -np.inf)
        allowed[part] = np.maximum(z[part], reach.max(1))
    out = final.copy()
    out[front, 2] = allowed
    return out


NECK_GAP = 0.012  # metres between the neckline and the skin of the neck
NECK_REACH = 0.07  # metres of cloth below the neckline that follow it
NECK_RISE = 0.025  # metres the neckline climbs the neck at the back (less towards the front)


def hug_neck(final: np.ndarray, source: np.ndarray, faces: np.ndarray, body_mesh, landmarks: dict,
             skip: np.ndarray | None = None) -> np.ndarray:
    """The neckline of a sewn open jacket drawn in around the neck, and raised at the back.

    Open at the front, the neckline is no ring: nothing holds it to the neck and
    the back sags away from it. Every point of the neckline goes NECK_GAP off the
    neck at its own height, the back no lower than the sides and up the neck by
    NECK_RISE (the sides and front stay at its base); the cloth just
    below follows, fading out over NECK_REACH.
    """
    from scipy.spatial import cKDTree

    from services.body_volume import BodyVolume
    from services.patterns.analyzer import boundary_edges, weld_ids
    from services.patterns.sewing import _smooth as _smooth_surface

    weld = weld_ids(source)
    count = int(weld.max()) + 1
    welded = weld[faces]
    flat = np.zeros((count, 3))
    flat[weld] = source
    points = np.zeros((count, 3))
    np.add.at(points, weld, final)
    points /= np.bincount(weld, minlength=count)[:, None]

    edge = np.unique(boundary_edges(welded))
    neck = np.asarray(landmarks["neck"], float)
    middle = (flat[:, 0].min() + flat[:, 0].max()) / 2
    top = flat[:, 1].max()
    # The neckline: the open edge at the top, across the neck (not the zipper's edges).
    ring = edge[(flat[edge, 1] > top - 0.12) & (np.abs(flat[edge, 0] - middle) < 0.12)]
    if skip is not None:  # a blazer's lapels: their edges are no neckline
        ring = ring[~skip[ring]]
    ring = ring[flat[ring, 1] >= np.percentile(flat[ring, 1], 30) - 1e-6] if len(ring) else ring
    if len(ring) < 6:
        return final

    body = np.asarray(body_mesh.vertices)
    shift = np.zeros((len(ring), 3))
    sides = points[ring][np.argsort(np.abs(points[ring, 0] - neck[0]))[-4:], 1].mean()
    for k, i in enumerate(ring):
        p = points[i].copy()
        away = p[[0, 2]] - neck[[0, 2]]
        length = np.linalg.norm(away)
        if length < 1e-6:
            continue
        away /= length
        behind = float(np.clip(-away[1], 0, 1))  # 1 at the back of the neck, 0 at the sides
        if p[2] < neck[2]:  # the back: no lower than the sides
            p[1] = max(p[1], sides - 0.01)
        p[1] += NECK_RISE * np.sqrt(behind)
        slab = body[np.abs(body[:, 1] - p[1]) < 0.012]
        offset = slab[:, [0, 2]] - neck[[0, 2]]
        along = offset @ away
        aside = np.abs(offset[:, 0] * away[1] - offset[:, 1] * away[0])
        near = along[(along > 0) & (aside < 0.015)]
        if not len(near):
            continue
        wanted = near.max() + NECK_GAP
        if length > wanted:
            p[[0, 2]] = neck[[0, 2]] + away * wanted
        shift[k] = p - points[i]

    # The cloth below follows the nearest point of the neckline (on the pattern).
    distance, nearest = cKDTree(flat[ring]).query(flat)
    weight = np.clip(1 - distance / NECK_REACH, 0, 1)
    weight = weight * weight * (3 - 2 * weight)
    points += shift[nearest] * weight[:, None]
    points = _smooth_surface(points, welded, rounds=2)
    volume = BodyVolume(body, np.asarray(body_mesh.faces), close_gaps=False)
    points, _ = volume.push_out(points, margin=0.004, tolerance=0.001, max_push=0.03)
    return points[weld]


PRESS_ROUNDS = 12  # smoothing passes that iron a blazer's wool after the sewing


def press(final: np.ndarray, source: np.ndarray, faces: np.ndarray, body_mesh, rounds: int = PRESS_ROUNDS) -> np.ndarray:
    """A tailored garment ironed: the solver's small wrinkles smoothed out, kept off the body."""
    from services.body_volume import BodyVolume
    from services.patterns.analyzer import weld_ids
    from services.patterns.sewing import _smooth as _smooth_surface

    weld = weld_ids(source)
    count = int(weld.max()) + 1
    points = np.zeros((count, 3))
    np.add.at(points, weld, final)
    points /= np.bincount(weld, minlength=count)[:, None]
    points = _smooth_surface(points, weld[faces], rounds=rounds)
    volume = BodyVolume(np.asarray(body_mesh.vertices), np.asarray(body_mesh.faces), close_gaps=False)
    points, _ = volume.push_out(points, margin=0.006, tolerance=0.001, max_push=0.03)
    return points[weld]


TORSO_HALF = 0.2  # metres off the middle of the cut pattern that are the body, not the sleeves
DRAPE_TAPER = 0.12  # metres a blazer may come back in per metre it falls (it hangs nearly straight)
DRAPE_COLUMN = 0.025  # metres around the body within which cloth hangs from what is above it


def drape(final: np.ndarray, rest: np.ndarray, landmarks: dict, middle: float) -> np.ndarray:
    """A tailored body falls straight all round: from the chest, the shoulder blades and the sides.

    Around the body's axis (through the neck), no point of the body of the
    garment lies further in than the cloth above it, less DRAPE_TAPER per metre
    of fall: the cloth bridges the waist and the small of the back instead of
    following them, which gives the boxy, straight cut of a blazer.
    """
    neck = np.asarray(landmarks["neck"], float)
    body = np.flatnonzero(np.abs(rest[:, 0] - middle) < TORSO_HALF)
    if len(body) < 10:
        return final
    offset = final[body][:, [0, 2]] - neck[[0, 2]]
    radius = np.linalg.norm(offset, axis=1)
    angle = np.arctan2(offset[:, 1], offset[:, 0])
    y = final[body, 1]
    allowed = radius.copy()
    for start in range(0, len(body), 1024):
        part = slice(start, start + 1024)
        turn = np.abs((angle[part, None] - angle[None] + np.pi) % (2 * np.pi) - np.pi)
        above = (turn * radius[part, None] < DRAPE_COLUMN) & (y[None] > y[part, None])
        reach = np.where(above, radius[None] - DRAPE_TAPER * (y[None] - y[part, None]), -np.inf)
        allowed[part] = np.maximum(radius[part], reach.max(1))
    out = final.copy()
    scale = allowed / np.maximum(radius, 1e-6)
    out[body, 0] = neck[0] + offset[:, 0] * scale
    out[body, 2] = neck[2] + offset[:, 1] * scale
    return out


CLOSE_REACH = 0.1  # metres of the front, from its edge, that move to close a blazer below its button
CLOSE_FADE = 0.08  # metres above the button over which the closing fades out (the lapels open)


def close_front(final: np.ndarray, rest: np.ndarray, edge: np.ndarray, middle: float, button: float,
                centre_x: float) -> np.ndarray:
    """The two fronts of a blazer brought together below its button, where it is buttoned.

    `edge` marks the points of the cut's edge; `centre_x` is the body's middle
    after the sewing. Each front moves sideways by its edge's distance from the
    middle at that height (measured below the button), fully at the edge and
    fading over CLOSE_REACH; above the button it fades out over CLOSE_FADE.
    """
    out = final.copy()
    for side in (-1.0, 1.0):
        mine = (rest[:, 0] - middle) * side > 0
        rim = np.flatnonzero(edge & mine & (rest[:, 1] <= button))
        if len(rim) < 2:
            continue
        order = np.argsort(rest[rim, 1])
        gap = (final[rim[order], 0] - centre_x) * side
        points = np.flatnonzero(mine & (rest[:, 2] > 0) & (np.abs(rest[:, 0] - middle) < TORSO_HALF))
        shift = np.interp(rest[points, 1], rest[rim[order], 1], gap)
        near = np.clip(1 - (np.abs(rest[points, 0] - middle) - np.abs(rest[rim, 0] - middle).min()) / CLOSE_REACH, 0, 1)
        low = np.clip(1 - (rest[points, 1] - button) / CLOSE_FADE, 0, 1)
        weight = near * near * (3 - 2 * near) * low * low * (3 - 2 * low)
        out[points, 0] -= side * np.maximum(shift, 0) * weight
    return out


SLEEVE_EASE = 0.015  # metres a blazer's sleeve keeps off the arm
SLEEVE_TAKE = 0.6  # share of the rest of the gap the sleeve is taken in by
ARM_RADIUS = 0.08  # metres around the arm's bones that are the arm
SLEEVE_START = 0.04  # metres beyond the body of the pattern over which the sleeves get taken in fully


def snug_sleeves(final: np.ndarray, rest: np.ndarray, body_mesh, landmarks: dict, middle: float) -> np.ndarray:
    """A blazer's sleeves taken in close to the arms (not to the torso beside them)."""
    from scipy.spatial import cKDTree

    neck = np.asarray(landmarks["neck"], float)
    body = np.asarray(body_mesh.vertices)
    out = final.copy()
    for name in ("left-shoulder", "right-shoulder"):
        shoulder = np.asarray(landmarks[name], float)
        side = 1.0 if shoulder[0] > neck[0] else -1.0
        bone = [shoulder] + [np.asarray(landmarks[name.replace("shoulder", joint)], float) for joint in ("elbow", "wrist")]
        near = np.full(len(body), np.inf)
        for start, end in zip(bone, bone[1:]):  # the arm: body points around its bones
            t = np.clip((body - start) @ (end - start) / max(float((end - start) @ (end - start)), 1e-9), 0, 1)
            near = np.minimum(near, np.linalg.norm(body - (start + t[:, None] * (end - start)), axis=1))
        arm = body[near < ARM_RADIUS]
        sleeve = np.flatnonzero((rest[:, 0] - middle) * side > TORSO_HALF)
        if len(arm) < 50 or not len(sleeve):
            continue
        distance, nearest = cKDTree(arm).query(final[sleeve])
        towards = (final[sleeve] - arm[nearest]) / np.maximum(distance, 1e-9)[:, None]
        taken = np.maximum(distance - SLEEVE_EASE, 0) * SLEEVE_TAKE
        weight = np.clip(((rest[sleeve, 0] - middle) * side - TORSO_HALF) / SLEEVE_START, 0, 1)
        out[sleeve] -= towards * (taken * weight * weight * (3 - 2 * weight))[:, None]
    return out
