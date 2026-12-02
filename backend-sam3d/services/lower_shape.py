"""Give sewn pants the leg shape of their photo.

The sewing threads each leg onto the bones and lets the cloth hang, so a barrel,
wide or flared cut comes out as a straight tube (real jeans hold their shape,
the simulated cloth does not). Afterwards every height of each leg gets back the
width and the sideways curve measured in the photo, in proportion to the
avatar's waist. Used only by garments created from photos.
"""
from __future__ import annotations

import numpy as np

from services.body_volume import BodyVolume
from services.garment_creator import LEG_LEVELS
from services.garment_pipeline import _body_pants_profile
from services.patterns.analyzer import weld_ids
from services.patterns.sewing import _smooth as _smooth_surface
from services.patterns.sewing_lower import LowerBody

BLEND = 0.2  # share of the leg below the crotch where the shape fades in
# How much of the photo's volume each cut takes back. "holgado" is the half-way
# cut between straight (none) and barrel (all).
STRENGTH = {"abombado": 1.0, "acampanado": 1.0, "holgado": 0.5}
DEPTH_SHARE = 0.5  # the photo shows the width; front to back it grows half as much


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _even(values: np.ndarray) -> np.ndarray:
    """Level-to-level noise out of a profile, keeping its ends."""
    for _ in range(2):
        values = np.concatenate([values[:1], (values[:-2] + 2 * values[1:-1] + values[2:]) / 4, values[-1:]])
    return values


def _waist_and_hem(body_mesh, landmarks, garment_type: str):
    """(measures of the avatar, height of its waist, height where the type ends)."""
    profile = _body_pants_profile(
        np.asarray(body_mesh.vertices), landmarks, hem="knee" if garment_type == "shorts" else "ankle"
    )
    low = profile.body_min_y
    waist_y = float(low + profile.body_height * profile.waist_fraction)
    hem_y = float(low + profile.body_height * profile.low_fraction)
    return LowerBody(body_mesh, landmarks, waist_y, hem_y), waist_y, hem_y


def faces_down_to_the_photo_hem(
    final: np.ndarray, source: np.ndarray, faces: np.ndarray, measures: dict, body_mesh, landmarks: dict
) -> np.ndarray:
    """Which faces of sewn shorts remain once cut where the photo ends them.

    Every short is sewn down to the knee. The photo gives the leg below the
    crotch compared with the rise (waist to crotch); the same proportion is kept
    on the avatar by dropping the rows below, so the fit above does not change.
    """
    body, waist_y, _ = _waist_and_hem(body_mesh, landmarks, "shorts")
    rise, length = measures["rise"], measures["length"]
    wanted = body.crotch_y - (waist_y - body.crotch_y) * (length - rise) / rise
    level = np.round(source[:, 1] / ((length - rise) / 100.0), 3)  # 0 hem, 1 crotch
    cut = 0.0
    for row in np.unique(level[level < 0.8]):  # never closer to the crotch than that
        cut = row
        if np.median(final[level == row, 1]) >= wanted:
            break
    return level[faces].min(axis=1) >= cut - 1e-6


def restore_leg_shape(
    final: np.ndarray,  # sewn vertices (metres)
    source: np.ndarray,  # the same vertices in the flat mesh (metres, hem at y = 0)
    measures: dict,
    body_mesh,
    landmarks: dict,
    garment_type: str,
    faces: np.ndarray,
) -> np.ndarray:
    profile = measures["profile"]
    strength = STRENGTH[measures["style"]]
    body, waist_y, _ = _waist_and_hem(body_mesh, landmarks, garment_type)
    waist = body.torso_slab(waist_y)
    per_cm = float(np.ptp(waist[:, 0])) / measures["waist"]  # metres on the avatar per photo cm

    crotch = (measures["length"] - measures["rise"]) / 100.0
    level = source[:, 1] / crotch  # 0 at the hem, 1 at the crotch
    inner, outer = np.array(profile["inner"]), np.array(profile["outer"])
    half_width = (outer - inner) / 2 * per_cm
    centre_line = (outer + inner) / 2
    # Shape only adds volume: the sewn leg already fits the skin, so it is never
    # narrowed nor pulled inwards (a cut tighter than the calf stays as sewn).
    bow = np.maximum(centre_line - np.interp(LEG_LEVELS, [0.0, 1.0], centre_line[[0, -1]]), 0) * per_cm

    result = final.copy()
    for sign in (1.0, -1.0):  # the wearer's left is +x
        leg = np.flatnonzero((source[:, 0] * sign > 0) & (level < 1.0))
        centres, radii = [], []
        for height in LEG_LEVELS:
            near = leg[np.abs(level[leg] - min(height, 0.95)) < 0.07]
            points = final[near][:, [0, 2]]
            centre = (points.min(0) + points.max(0)) / 2
            centres.append(centre)
            radii.append(float(np.linalg.norm(points - centre, axis=1).mean()))
        centres = np.array(centres)
        scale = _even(np.clip(half_width / np.maximum(radii, 1e-4), 1.0, 1.9))

        scale = 1.0 + strength * (scale - 1.0)
        t = level[leg]
        centre = np.stack([np.interp(t, LEG_LEVELS, centres[:, k]) for k in (0, 1)], axis=1)
        grow = np.interp(t, LEG_LEVELS, scale)[:, None]
        shaped = centre + (final[leg][:, [0, 2]] - centre) * np.hstack([grow, 1 + DEPTH_SHARE * (grow - 1)])
        shaped[:, 0] += sign * strength * np.interp(t, LEG_LEVELS, bow)
        weight = _smooth((1.0 - t) / BLEND)[:, None]
        moved = final[leg][:, [0, 2]] * (1 - weight) + shaped * weight
        # Neither leg may cross into the other.
        moved[:, 0] = body.middle_x + sign * np.maximum((moved[:, 0] - body.middle_x) * sign, 0.004)
        result[leg, 0], result[leg, 2] = moved[:, 0], moved[:, 1]

    # Narrower cuts must still stay outside the skin; both copies of a seam move together.
    weld = weld_ids(source)
    count = np.bincount(weld)
    points = np.stack([np.bincount(weld, weights=result[:, k]) for k in range(3)], 1) / count[:, None]
    welded_faces = weld[faces]
    points = _smooth_surface(points, welded_faces, rounds=6)
    volume = BodyVolume(body.collision.vertices, body.collision.faces, close_gaps=False)
    points, _ = volume.push_out(points, margin=0.003, tolerance=0.001, max_push=0.03)
    points[:, 1] = np.maximum(points[:, 1], 0.004)  # wide hems rest on the floor, not under it
    return points[weld]
