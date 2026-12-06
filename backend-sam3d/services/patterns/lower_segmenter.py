"""Cut pants and shorts into their sewing pieces.

Pieces: front and back of each leg, and the waistband. Same two methods as the
shirt: the garment's own UV pattern when it has one, geometry otherwise (centre
seam, mid-depth side seams and a band at the waist). Object names are not used.
Small extras (pockets, belt loops, buttons) join the piece they sit on.
"""
from __future__ import annotations

import numpy as np

from services.patterns.analyzer import GarmentMesh, connected_faces, face_adjacency
from services.patterns.segmenter import (
    PIECE_NAMES,
    Segmentation,
    SegmentationError,
    _face_data,
)

LEG_PIECES = ("pant_front_left", "pant_front_right", "pant_back_left", "pant_back_right")
WAIST_BAND = 0.09  # share of a long garment's height taken by a missing waistband


def _compact(names: np.ndarray, method: str) -> Segmentation:
    present = [name for name in PIECE_NAMES if (names == name).any()]
    return Segmentation(np.array([present.index(name) for name in names]), present, method)


def _middle_depth(mesh: GarmentMesh, centers: np.ndarray, side: np.ndarray):
    """Mid-depth line (side seams) of one leg, as a function of height."""
    points = mesh.vertices[np.unique(mesh.faces[side])]
    low, high = points[:, 1].min(), points[:, 1].max()
    levels = np.linspace(low, high, 24)
    middle = np.array([
        (lambda s: (s[:, 2].min() + s[:, 2].max()) / 2 if len(s) > 3 else np.nan)(
            points[np.abs(points[:, 1] - level) < (high - low) / 18]
        )
        for level in levels
    ])
    known = np.isfinite(middle)
    return np.interp(centers[:, 1], levels[known], middle[known])


def _from_uv(mesh: GarmentMesh) -> Segmentation | None:
    if mesh.uv is None:
        return None
    islands = connected_faces(len(mesh.faces), face_adjacency(mesh.faces))
    count = int(islands.max()) + 1
    if not 4 <= count <= 400:
        return None
    centers, areas = _face_data(mesh)
    area = np.bincount(islands, weights=areas, minlength=count)
    center = np.stack(
        [np.bincount(islands, weights=areas * centers[:, k], minlength=count) for k in range(3)], 1
    ) / np.maximum(area, 1e-12)[:, None]
    low, high = mesh.vertices.min(0), mesh.vertices.max(0)
    height, middle_x = high[1] - low[1], (low[0] + high[0]) / 2

    # The four big panels reach far down; one per leg and face.
    big = sorted((k for k in range(count) if area[k] > 0.08 * area.sum()),
                 key=lambda k: area[k], reverse=True)
    panels: dict[str, int] = {}
    for sign, side in ((1, "left"), (-1, "right")):
        mine = [k for k in big if (center[k, 0] - middle_x) * sign > 0][:2]
        if len(mine) != 2:
            return None
        back, front = sorted(mine, key=lambda k: center[k, 2])
        panels[f"pant_front_{side}"], panels[f"pant_back_{side}"] = front, back

    names = np.full(len(mesh.faces), "", dtype=object)
    for name, island in panels.items():
        names[islands == island] = name
    for k in range(count):
        if k in panels.values():
            continue
        rows = islands == k
        points = mesh.vertices[np.unique(mesh.faces[rows])]
        if points[:, 1].min() > high[1] - 0.16 * height:
            names[rows] = "waistband"
        else:
            nearest = min(panels, key=lambda n: np.linalg.norm(center[panels[n]] - center[k]))
            names[rows] = nearest
    return _compact(names, "uv")


def _from_geometry(mesh: GarmentMesh) -> Segmentation:
    centers, _ = _face_data(mesh)
    low, high = mesh.vertices.min(0), mesh.vertices.max(0)
    height, middle_x = high[1] - low[1], (low[0] + high[0]) / 2
    names = np.full(len(mesh.faces), "", dtype=object)
    for sign, side in ((1, "left"), (-1, "right")):
        mine = (centers[:, 0] - middle_x) * sign > 0 if sign > 0 else (centers[:, 0] <= middle_x)
        if mine.sum() < 4:
            raise SegmentationError("No se pudieron separar las dos piernas.")
        ahead = centers[:, 2] >= _middle_depth(mesh, centers, mine)
        names[mine & ahead] = f"pant_front_{side}"
        names[mine & ~ahead] = f"pant_back_{side}"
    names[centers[:, 1] > high[1] - WAIST_BAND * height] = "waistband"
    return _compact(names, "geometry")


def segment_skirt(mesh: GarmentMesh) -> Segmentation:
    """Front and back panels of a skirt made from photos: its two UV islands (front on the left)."""
    if mesh.uv is not None:
        u = mesh.uv[mesh.faces][..., 0].mean(axis=1)
        front = u < 0.5
    else:
        front = mesh.vertices[mesh.faces][..., 2].mean(axis=1) >= np.median(mesh.vertices[:, 2])
    if front.all() or not front.any():
        raise SegmentationError("No se pudieron separar el delantero y el trasero de la falda.")
    return Segmentation(np.where(front, 0, 1), ["skirt_front", "skirt_back"], "uv")


def segment_lower(mesh: GarmentMesh, method: str = "auto") -> Segmentation:
    result = _from_uv(mesh) if method in ("auto", "uv") else None
    if result is None:
        if method == "uv":
            raise SegmentationError("La prenda no trae un patronaje utilizable en sus UV.")
        result = _from_geometry(mesh)
    if not all(name in result.pieces for name in LEG_PIECES):
        raise SegmentationError("No se pudieron separar delantero y trasero de cada pierna.")
    return result
