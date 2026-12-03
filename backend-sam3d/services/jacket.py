"""Jackets: a long-sleeve shirt with the front cut open at the zipper.

It is sewn as the shirt is; here only its pieces are told apart for the photos:
two front halves, the back and the sleeves.
"""
from __future__ import annotations

import numpy as np

from services.patterns.analyzer import GarmentMesh, connected_faces, face_adjacency
from services.patterns.segmenter import (
    PIECE_NAMES,
    Segmentation,
    SegmentationError,
    _face_data,
    _split_sleeves,
)

SIDE_SHARE = 0.22  # an island this far off the centre (of the width) is a sleeve


def segment_jacket(mesh: GarmentMesh) -> Segmentation:
    """Pieces by UV island: two front halves, the back and the sleeves.

    The wearer's left is +x for a garment facing +z.
    """
    if mesh.uv is None:
        raise SegmentationError("La chaqueta necesita UV: cada pieza del patrón es una isla.")
    islands = connected_faces(len(mesh.faces), face_adjacency(mesh.faces))
    count = int(islands.max()) + 1
    centers, areas = _face_data(mesh)
    area = np.bincount(islands, weights=areas, minlength=count)
    centre = np.stack(
        [np.bincount(islands, weights=areas * centers[:, k], minlength=count) for k in range(3)], 1
    ) / np.maximum(area, 1e-12)[:, None]
    low, high = mesh.vertices.min(0), mesh.vertices.max(0)
    middle = (low[0] + high[0]) / 2
    # The collar: a strip high up at the middle, narrow from top to bottom.
    span = high - low
    collars = [
        k for k in range(count)
        if centre[k, 1] > high[1] - 0.12 * span[1] and abs(centre[k, 0] - middle) < 0.1 * span[0]
        and area[k] < 0.12 * area.sum()
        and np.ptp(mesh.vertices[np.unique(mesh.faces[islands == k])][:, 1]) < 0.25 * span[1]
    ]
    big = [k for k in range(count) if area[k] > 0.03 * area.sum() and k not in collars]
    sides = [k for k in big if abs(centre[k, 0] - middle) > SIDE_SHARE * (high[0] - low[0])]
    torso = [k for k in big if k not in sides]
    if len(torso) != 3 or len(sides) != 2:
        raise SegmentationError("No se reconocieron los delanteros, la espalda y las mangas de la chaqueta.")
    back = min(torso, key=lambda k: centre[k, 2])
    fronts = [k for k in torso if k != back]

    # Reuse the shirt's sleeve cut (front and back halves) on a temporary naming.
    names = np.empty(count, dtype=object)
    names[back] = "back"
    for k in fronts:
        names[k] = "front"
    for k in sides:
        names[k] = "sleeve_left" if centre[k, 0] > middle else "sleeve_right"
    for k in collars:
        names[k] = "collar"
    for k in range(count):  # small extras join the nearest big island
        if names[k] is None:
            names[k] = names[min(big, key=lambda j: np.linalg.norm(centre[j] - centre[k]))]
    temporary = ["front", "back", "sleeve_left", "sleeve_right"] + (["collar"] if collars else [])
    labels = np.array([temporary.index(names[k]) for k in islands])
    cut = _split_sleeves(mesh, Segmentation(labels, temporary, "uv"))

    pieces = np.array(cut.pieces, dtype=object)[cut.labels]
    for k in fronts:
        pieces[islands == k] = "front_left" if centre[k, 0] > middle else "front_right"
    present = [name for name in PIECE_NAMES if (pieces == name).any()]
    return Segmentation(np.array([present.index(n) for n in pieces]), present, "uv")
