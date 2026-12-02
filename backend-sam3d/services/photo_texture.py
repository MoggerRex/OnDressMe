"""Texture a garment with its front and back photos, cut like the 3D pieces.

1. DINOv2 + GrabCut separate the garment from the photo background.
2. The 3D garment is drawn from the front (or back): the "template".
3. The two outlines are matched point by point, in order, comparing position and
   DINOv2 features (neck with neck, cuff with cuff, hem with hem).
4. A thin-plate warp built on those matches carries every point of the 3D pieces
   into the photo: the cut-outs are the model's own pieces, and they are its UVs.

Limits: one photo per side, taken from the front of a spread-out garment on a
plain background; faces seen edge-on (sides, underside of sleeves) stretch.
"""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import trimesh
from PIL import Image, ImageOps
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

from services.patterns.analyzer import GarmentMesh, boundary_edges, boundary_loops, from_scene
from services.patterns.segmenter import Segmentation

DINO_REPO = Path.home() / ".cache" / "torch" / "hub" / "facebookresearch_dinov2_main"
DINO_SIZE = 518  # 37 x 37 patches of 14 px
PHOTO_SIZE = 1024  # largest side kept from a photo (also the atlas resolution)
CONTOUR_POINTS = 200
PLAIN_SPREAD = 2.0  # colour variation of the border (Lab) below which the backdrop is flat
GRADIENT_SPREAD = 3.0  # the same, around a fitted gradient
PLAIN_TOLERANCE = 4.0  # distance to the backdrop colour that still is backdrop
PURE_WHITE = 250.0  # lightness (0-255) from which a backdrop is taken as pure white
COLOURED = 8.0  # hue distance from the backdrop above which a garment has colour of its own
SHADOW_REACH = 100.0  # a shadow is a neutral grey at most this far from the backdrop


class PhotoError(ValueError):
    pass


@lru_cache(maxsize=1)
def _dino():
    import torch

    if not DINO_REPO.is_dir():
        raise PhotoError("Falta DINOv2 en la caché de torch hub.")
    model = torch.hub.load(str(DINO_REPO), "dinov2_vits14", source="local")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return model.eval().to(device), device


def _features(image: np.ndarray) -> np.ndarray:
    """Unit DINOv2 features of a square RGB image: (37, 37, channels)."""
    import torch

    model, device = _dino()
    small = cv2.resize(image, (DINO_SIZE, DINO_SIZE), interpolation=cv2.INTER_AREA)
    data = (small.astype(np.float32) / 255.0 - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    tensor = torch.from_numpy(data.transpose(2, 0, 1)[None].astype(np.float32)).to(device)
    with torch.inference_mode():
        tokens = model.forward_features(tensor)["x_norm_patchtokens"][0]
    tokens = torch.nn.functional.normalize(tokens, dim=1).cpu().numpy()
    side = DINO_SIZE // 14
    return tokens.reshape(side, side, -1)


def load_photo(contents: bytes) -> np.ndarray:
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(contents)))
        image.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
        if image.mode in ("RGBA", "LA", "P"):  # a cut-out photo: keep it on white
            image = image.convert("RGBA")
            alpha = image.getchannel("A")
            image = Image.composite(image, Image.new("RGBA", image.size, "white"), alpha)
        return np.array(image.convert("RGB"))
    except Exception as error:
        raise PhotoError("No se pudo leer la foto.") from error


def garment_mask(photo: np.ndarray) -> np.ndarray:
    """Boolean mask of the garment: what does not look like the photo's border."""
    height, width = photo.shape[:2]
    features = _features(photo)
    side = features.shape[0]
    border = np.zeros((side, side), bool)
    border[[0, -1], :] = border[:, [0, -1]] = True
    background = features[border]
    # Similarity of every patch to its closest border patches.
    similarity = np.sort(features.reshape(side * side, -1) @ background.T, axis=1)[:, -5:].mean(1)
    centre = np.zeros((side, side), bool)
    centre[side // 3 : 2 * side // 3, side // 3 : 2 * side // 3] = True
    cut = (np.quantile(similarity[centre.ravel()], 0.5) + np.median(similarity[border.ravel()])) / 2
    likely = cv2.resize((similarity.reshape(side, side) < cut).astype(np.float32), (width, height)) > 0.5

    # GrabCut refines the 14 px patches to the real edge, by colour.
    margin = max(2, min(height, width) // 100)
    guess = np.where(likely, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    guess[:margin], guess[-margin:] = cv2.GC_BGD, cv2.GC_BGD
    guess[:, :margin], guess[:, -margin:] = cv2.GC_BGD, cv2.GC_BGD
    # Colours far from the border's are garment even where DINO hesitated.
    lab = cv2.cvtColor(photo, cv2.COLOR_RGB2LAB).astype(np.float32)
    frame = np.concatenate([lab[:margin].reshape(-1, 3), lab[-margin:].reshape(-1, 3),
                            lab[:, :margin].reshape(-1, 3), lab[:, -margin:].reshape(-1, 3)])
    backdrop, smooth = np.broadcast_to(np.median(frame, axis=0), lab.shape), None
    spread = np.quantile(np.linalg.norm(frame - np.median(frame, axis=0), axis=1), 0.95)
    if spread >= PLAIN_SPREAD:  # perhaps a studio gradient: model it point by point
        smooth, residual = _smooth_backdrop(lab, likely, margin)
        if residual < GRADIENT_SPREAD:
            backdrop, spread = smooth, residual
    distance = np.linalg.norm(lab - backdrop, axis=2)
    guess[(distance > max(3 * spread, 20)) & (guess != cv2.GC_BGD)] = cv2.GC_PR_FGD
    # On a studio backdrop (flat, or a smooth gradient), whatever has exactly its
    # colour and reaches the border is background, whatever the patches said. The
    # tolerance is tight so white stripes of a garment on white stay.
    plain = spread < PLAIN_SPREAD or backdrop is smooth
    if plain:
        same = distance <= max(2 * spread, PLAIN_TOLERANCE)
        # Around a coloured garment, what is merely a darker backdrop is its
        # shadow, on every side. A neutral garment cannot be told from it.
        chroma = np.linalg.norm(lab[..., 1:] - backdrop[..., 1:], axis=2)
        garment = likely & (distance > 20)
        # Not on a pure white backdrop: there the same test would take the
        # garment's own white stripes and logos for shadow.
        grey_backdrop = backdrop is smooth or np.median(backdrop[..., 0]) < PURE_WHITE
        if grey_backdrop and garment.any() and np.median(chroma[garment]) > COLOURED:
            same |= (chroma < 6) & (lab[..., 0] < backdrop[..., 0]) & (distance < SHADOW_REACH)
        same = same.astype(np.uint8)
        # Only wide stretches lead the way in: a thin white trim touching the
        # backdrop is not a path into the garment.
        thin = np.ones((max(5, min(height, width) // 80) | 1,) * 2, np.uint8)
        count, labels = cv2.connectedComponents(cv2.morphologyEx(same, cv2.MORPH_OPEN, thin))
        outside = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
        wide = np.isin(labels, outside[outside != 0]).astype(np.uint8)
        guess[(cv2.dilate(wide, thin) > 0) & (same > 0)] = cv2.GC_BGD
    if not (guess == cv2.GC_PR_FGD).any():
        raise PhotoError("No se distingue la prenda del fondo. Usa un fondo liso y de otro color.")
    cv2.grabCut(photo, guess, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
    mask = np.isin(guess, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    if plain:
        # GrabCut drops thin white trims because they share the backdrop's colour.
        # Bring them back where trims are (collar and shoulders): lower down, a
        # thin slit of backdrop between sleeve and body must stay empty.
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, thin)
        rows = np.flatnonzero(mask.any(axis=1))
        trims = np.arange(height)[:, None] < rows[0] + 0.25 * (rows[-1] - rows[0]) if len(rows) else False
        mask |= closed & ((guess != cv2.GC_BGD) & trims).astype(np.uint8)
        mask = _without_shadow(mask, lab, backdrop, distance)

    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count <= 1:
        raise PhotoError("No se encontró la prenda en la foto.")
    mask = labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if not 0.05 < mask.mean() < 0.95:
        raise PhotoError("No se distingue la prenda del fondo. Usa un fondo liso y de otro color.")
    return mask


def _smooth_backdrop(lab: np.ndarray, likely: np.ndarray, margin: int):
    """A studio gradient as a smooth surface, and how far the border is from it.

    A fifth-degree surface in x and y per channel (a vignette needs it), fitted to the pixels away from the garment;
    what does not follow it (shadows, stray parts of the garment) is left out of
    later rounds. A textured or busy background gives a large residual.
    """
    height, width = lab.shape[:2]
    grow = np.ones((max(3, min(height, width) // 20) | 1,) * 2, np.uint8)
    away = cv2.dilate(likely.astype(np.uint8), grow) == 0
    border = np.zeros((height, width), bool)
    border[:margin] = border[-margin:] = border[:, :margin] = border[:, -margin:] = True
    y, x = np.mgrid[0:height, 0:width] / np.array([height, width])[:, None, None] - 0.5
    terms = np.stack([x**i * y**j for i in range(6) for j in range(6 - i)], axis=-1).astype(np.float32)
    step = max(1, int(np.sqrt(height * width / 40000)))
    use = (away | border)[::step, ::step]
    sample, values = terms[::step, ::step][use], lab[::step, ::step][use]
    keep = np.ones(len(sample), bool)
    for _ in range(4):
        weights = np.linalg.lstsq(sample[keep], values[keep], rcond=None)[0]
        error = np.linalg.norm(sample @ weights - values, axis=1)
        keep = error <= max(2.5 * np.median(error), 1.5)
    surface = terms @ weights
    # Judged on most of the border: the corners of a vignette may stray.
    return surface, float(np.quantile(np.linalg.norm(lab[border] - surface[border], axis=1), 0.75))


def _without_shadow(mask: np.ndarray, lab: np.ndarray, backdrop: np.ndarray, distance: np.ndarray) -> np.ndarray:
    """Remove the soft grey shadow a garment casts under its hems on a studio backdrop.

    Only below the lowest pixel of each column that is garment for sure (another
    hue, or far from the backdrop), so light stripes elsewhere are never touched.
    """
    grey = (np.linalg.norm(lab[..., 1:] - backdrop[..., 1:], axis=2) < 6) & (distance < SHADOW_REACH)
    solid = (mask > 0) & ~grey
    height = mask.shape[0]
    lowest = np.where(solid.any(axis=0), height - 1 - solid[::-1].argmax(axis=0), height)
    below = np.arange(height)[:, None] > lowest[None, :]
    return np.where(below & grey, 0, mask).astype(np.uint8)


def _contour(mask: np.ndarray) -> np.ndarray:
    """CONTOUR_POINTS outline points, evenly spaced, starting at the top centre."""
    contours = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    points = max(contours, key=cv2.contourArea)[:, 0].astype(float)
    # Same turning direction in both outlines.
    x, y = points[:, 0], points[:, 1]
    if np.sum(x * np.roll(y, -1) - y * np.roll(x, -1)) < 0:
        points = points[::-1]
    middle = (points[:, 0].min() + points[:, 0].max()) / 2
    near = np.abs(points[:, 0] - middle) <= 0.02 * np.ptp(points[:, 0]) + 1
    start = np.flatnonzero(near)[np.argmin(points[near, 1])]
    points = np.roll(points, -start, axis=0)
    closed = np.vstack([points, points[:1]])
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))])
    at = np.linspace(0, length[-1], CONTOUR_POINTS, endpoint=False)
    return np.stack([np.interp(at, length, closed[:, k]) for k in (0, 1)], axis=1)


def _framed(image: np.ndarray, mask: np.ndarray):
    """The garment alone, grey on white, centred in a square (what DINO compares).

    Returns the square image and the (offset, scale) that maps pixels into it.
    """
    ys, xs = np.nonzero(mask)
    side = 1.15 * max(np.ptp(xs), np.ptp(ys))
    offset = np.array([(xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2]) - side / 2
    scale = DINO_SIZE / side
    matrix = np.array([[scale, 0, -offset[0] * scale], [0, scale, -offset[1] * scale]])
    grey = np.where(mask, cv2.cvtColor(image, cv2.COLOR_RGB2GRAY), 255).astype(np.uint8)
    square = cv2.warpAffine(grey, matrix, (DINO_SIZE, DINO_SIZE), borderValue=255)
    return cv2.cvtColor(square, cv2.COLOR_GRAY2RGB), offset, scale


def _contour_descriptors(image, mask, points):
    """DINOv2 feature and outline direction at every contour point."""
    square, offset, scale = _framed(image, mask)
    features = _features(square)
    tangent = np.roll(points, -3, axis=0) - np.roll(points, 3, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1), 1e-9)[:, None]
    inward = np.stack([-tangent[:, 1], tangent[:, 0]], axis=1)
    sample = (points - offset) * scale + inward * 10  # a little inside the garment
    grid = np.clip(sample / 14 - 0.5, 0, features.shape[0] - 1)
    low = np.floor(grid).astype(int)
    high = np.minimum(low + 1, features.shape[0] - 1)
    wx, wy = (grid - low).T
    value = (
        features[low[:, 1], low[:, 0]] * ((1 - wx) * (1 - wy))[:, None]
        + features[low[:, 1], high[:, 0]] * (wx * (1 - wy))[:, None]
        + features[high[:, 1], low[:, 0]] * ((1 - wx) * wy)[:, None]
        + features[high[:, 1], high[:, 0]] * (wx * wy)[:, None]
    )
    return value / np.linalg.norm(value, axis=1)[:, None], tangent


def _ordered_match(cost: np.ndarray) -> np.ndarray:
    """For each template point, the photo point: same cyclic order, least cost."""
    rows, cols = cost.shape
    band = cols // 6
    total = np.full((rows + 1, cols + 1), np.inf)
    total[0, 0] = 0
    step = np.zeros((rows + 1, cols + 1), np.int8)
    table = np.pad(cost, ((0, 1), (0, 1)), mode="wrap")  # closes the loop
    for i in range(rows + 1):
        for j in range(max(0, i - band), min(cols + 1, i + band + 1)):
            if i == 0 and j == 0:
                continue
            options = (
                total[i - 1, j - 1] if i and j else np.inf,
                total[i - 1, j] if i else np.inf,
                total[i, j - 1] if j else np.inf,
            )
            best = int(np.argmin(options))
            total[i, j] = options[best] + table[i, j]
            step[i, j] = best
    match: list[list[int]] = [[] for _ in range(rows + 1)]
    i, j = rows, cols
    while i or j:
        match[i].append(j)
        best = step[i, j]
        i, j = (i - 1, j - 1) if best == 0 else (i - 1, j) if best == 1 else (i, j - 1)
    match[0].append(0)
    return np.array([np.mean(m) for m in match[:rows]])


def _torso_anchors(source, matched, torso_mask, held=None):
    """Interior points of the body panels, placed by the body's own outline.

    Without them the sleeves' outline would bend the print whenever the photo's
    sleeves are longer or held differently than the model's.
    """
    distance = cv2.distanceTransform((~torso_mask).astype(np.uint8), cv2.DIST_L2, 3)
    pixels = np.clip(source.astype(int), 0, np.array(torso_mask.shape[::-1]) - 1)
    own = distance[pixels[:, 1], pixels[:, 0]] <= 4  # outline points of the body panels
    if own.sum() < 20:
        return np.empty((0, 2)), np.empty((0, 2))
    ys, xs = np.mgrid[0 : torso_mask.shape[0] : 70, 0 : torso_mask.shape[1] : 70]
    inner = cv2.erode(torso_mask.astype(np.uint8), np.ones((61, 61), np.uint8))
    anchors = np.stack([xs.ravel(), ys.ravel()], axis=1)[inner[ys.ravel(), xs.ravel()] > 0].astype(float)
    if held is not None and len(held):  # and drop the grid points crowding them
        anchors = anchors[np.linalg.norm(anchors[:, None] - held[None], axis=2).min(axis=1) > 40]
        anchors = np.vstack([anchors, held])
    placed = np.empty_like(anchors)
    for k in (0, 1):  # width and length scale on their own
        placed[:, k] = np.polyval(np.polyfit(source[own, k], matched[own, k], 1), anchors[:, k])
    return anchors, placed


def match_outlines(template_image, template_mask, photo, photo_mask, torso_mask=None, held=None):
    """Thin-plate warp taking template pixels to photo pixels."""
    source = _contour(template_mask)
    target = _contour(photo_mask)
    source_feature, source_tangent = _contour_descriptors(template_image, template_mask, source)
    target_feature, target_tangent = _contour_descriptors(photo, photo_mask, target)

    def normalised(points):  # position within the bounding box
        return (points - points.min(0)) / np.maximum(np.ptp(points, axis=0), 1e-9)

    position = np.linalg.norm(normalised(source)[:, None] - normalised(target)[None], axis=2)
    cost = (
        position
        + 0.8 * (1 - source_feature @ target_feature.T)
        + 0.3 * (1 - source_tangent @ target_tangent.T)
    )
    index = _ordered_match(cost)
    closed = np.vstack([target, target[:1]])
    matched = np.stack(
        [np.interp(index, np.arange(CONTOUR_POINTS + 1), closed[:, k]) for k in (0, 1)], axis=1
    )
    scale = float(np.ptp(source, axis=0).max())
    points, targets = source[::2], matched[::2]
    if torso_mask is not None:
        anchors, placed = _torso_anchors(source, matched, torso_mask, held)
        points, targets = np.vstack([points, anchors]), np.vstack([targets, placed])
    warp = RBFInterpolator(points / scale, targets, kernel="thin_plate_spline", smoothing=1e-3)
    return lambda points: warp(np.asarray(points, dtype=float) / scale)


def _view_coordinates(mesh: GarmentMesh, back: bool):
    """Mesh vertices as template pixels (and depth) seen from the front or back."""
    vertices = mesh.vertices
    low, high = vertices.min(0), vertices.max(0)
    scale = 760.0 / max(high[0] - low[0], high[1] - low[1])
    x = (high[0] - vertices[:, 0]) if back else (vertices[:, 0] - low[0])
    pixels = np.stack([x, high[1] - vertices[:, 1]], axis=1) * scale + 40
    size = (int((high[1] - low[1]) * scale) + 80, int((high[0] - low[0]) * scale) + 80)
    depth = -vertices[:, 2] if back else vertices[:, 2]
    return pixels, depth, size


def render_template(mesh: GarmentMesh, back: bool, faces: np.ndarray | None = None):
    """Shaded drawing of the 3D garment (or of some `faces`) and its silhouette."""
    faces = mesh.faces if faces is None else faces
    pixels, depth, size = _view_coordinates(mesh, back)
    triangles = mesh.vertices[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
    shade = (90 + 120 * np.abs(normals[:, 2])).astype(int)
    image = np.full((*size, 3), 255, np.uint8)
    mask = np.zeros(size, np.uint8)
    points = np.round(pixels[faces]).astype(np.int32)
    for face in np.argsort(depth[faces].mean(1)):
        value = int(shade[face])
        cv2.fillConvexPoly(image, points[face], (value, value, value))
        cv2.fillConvexPoly(mask, points[face], 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return image, mask.astype(bool), pixels


def torso_silhouette(mesh: GarmentMesh, segmentation: Segmentation, back: bool):
    """Silhouette of the body panels of a top, or None when there are no sleeves."""
    sleeve = np.array(["sleeve" in n or "cuff" in n for n in segmentation.pieces])[segmentation.labels]
    if not sleeve.any():
        return None
    return render_template(mesh, back, mesh.faces[~sleeve])[1]


def neckline(mesh: GarmentMesh) -> np.ndarray:
    """Welded ids of the deepest part of the front neckline."""
    points = mesh.welded_vertices
    loops = [l for l in boundary_loops(boundary_edges(mesh.welded_faces)) if len(l) >= 8]
    if not loops:
        return np.zeros(0, dtype=int)
    loop = max(loops, key=lambda l: points[l, 1].mean())
    ahead = loop[points[loop, 2] >= np.median(points[loop, 2])]
    low, high = points[ahead, 1].min(), points[ahead, 1].max()
    return ahead[points[ahead, 1] < low + 0.5 * (high - low)]


def back_faces(mesh: GarmentMesh, segmentation: Segmentation) -> np.ndarray:
    """Which faces take the back photo: by piece name, else by their side."""
    names = np.array(segmentation.pieces)[segmentation.labels]
    behind = np.array(["back" in name for name in names])
    ahead = np.array(["front" in name for name in names])
    other = ~(behind | ahead)  # collar, cuffs, waistband
    if other.any():
        centres = mesh.vertices[mesh.faces].mean(1)
        for face in np.flatnonzero(other):
            near = (ahead | behind) & (np.abs(centres[:, 1] - centres[face, 1]) < 0.05 * np.ptp(centres[:, 1]))
            middle = centres[near, 2].mean() if near.any() else centres[:, 2].mean()
            behind[face] = centres[face, 2] < middle
    return behind


def _fill_background(photo: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Spread the garment's colours outwards, so edges never sample background."""
    inner = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    rows, cols = distance_transform_edt(~inner, return_distances=False, return_indices=True)
    return photo[rows, cols]


def _preview(photo, warped, mesh, segmentation, chosen, colors) -> np.ndarray:
    """The photo with the cut-out of every piece drawn over it."""
    preview = photo.copy()
    for index, name in enumerate(segmentation.pieces):
        faces = np.flatnonzero((segmentation.labels == index) & chosen)
        if not len(faces):
            continue
        mask = np.zeros(photo.shape[:2], np.uint8)
        for triangle in np.round(warped[mesh.faces[faces]]).astype(np.int32):
            cv2.fillConvexPoly(mask, triangle, 1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        color = tuple(int(colors[name][i : i + 2], 16) for i in (1, 3, 5))
        preview[mask > 0] = (0.65 * preview[mask > 0] + 0.35 * np.array(color)).astype(np.uint8)
        contours = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
        cv2.drawContours(preview, contours, -1, color, 2)
    return preview


def cut_photos(
    mesh: GarmentMesh,
    segmentation: Segmentation,
    front_photo: np.ndarray,
    back_photo: np.ndarray,
    colors: dict[str, str],
    hold_neck: bool = False,  # garment without a collar piece (made from photos)
):
    """(atlas image, per face-corner UVs, [front preview, back preview])."""
    behind = back_faces(mesh, segmentation)
    height = max(front_photo.shape[0], back_photo.shape[0])
    width = front_photo.shape[1] + back_photo.shape[1]
    atlas = np.zeros((height, width, 3), np.uint8)
    uv = np.zeros((len(mesh.faces), 3, 2))
    previews, left = [], 0
    for back, photo in ((False, front_photo), (True, back_photo)):
        mask = garment_mask(photo)
        template_image, template_mask, pixels = render_template(mesh, back)
        torso = torso_silhouette(mesh, segmentation, back)
        held = None
        if hold_neck and not back:
            # Keep the collar of the photo on the edge of the neckline.
            own = np.array([np.flatnonzero(mesh.weld == i)[0] for i in neckline(mesh)], dtype=int)
            held = pixels[own]
        warp = match_outlines(template_image, template_mask, photo, mask, torso, held)
        warped = warp(pixels)
        chosen = behind == back
        h, w = photo.shape[:2]
        atlas[:h, left : left + w] = _fill_background(photo, mask)
        corner = warped[mesh.faces[chosen]]
        corner = np.clip(corner, 0, [w - 1, h - 1]) + [left + 0.5, 0.5]
        uv[chosen] = corner / [width, height]
        previews.append(_preview(photo, warped, mesh, segmentation, chosen, colors))
        left += w
    uv[..., 1] = 1 - uv[..., 1]  # trimesh counts v from the bottom
    return atlas, uv, previews


def match_faces(source: GarmentMesh, fitted: GarmentMesh) -> np.ndarray | None:
    """For each corner of the fitted faces, its (face, corner) in the source.

    Sewing keeps the topology. The direct fit goes through Blender, which splits
    vertices and drops a few faces, but keeps the UVs: faces are found by them.
    """
    corner = np.arange(3)
    if len(source.faces) == len(fitted.faces) and np.array_equal(source.faces, fitted.faces):
        face = np.repeat(np.arange(len(fitted.faces))[:, None], 3, axis=1)
        return np.stack([face, np.broadcast_to(corner, face.shape)], axis=-1)
    if source.uv is None or fitted.uv is None:
        return None

    def keys(mesh):  # separate objects were shifted apart in UV: undo it
        return np.mod(mesh.uv, 1.0)[mesh.faces]

    own, wanted = keys(source), keys(fitted)
    tree = cKDTree(own.reshape(len(own), 6))
    results = [tree.query(np.roll(wanted, -turn, axis=1).reshape(len(wanted), 6)) for turn in range(3)]
    distances = np.stack([r[0] for r in results], axis=1)
    turn = distances.argmin(axis=1)
    rows = np.arange(len(wanted))
    if np.mean(distances[rows, turn] < 1e-3) < 0.995:
        return None
    face = np.stack([r[1] for r in results], axis=1)[rows, turn]
    return np.stack([np.repeat(face[:, None], 3, axis=1), (corner[None] - turn[:, None]) % 3], axis=-1)


def textured_glb(fitted: GarmentMesh, atlas: np.ndarray, uv: np.ndarray, lining: bool = False) -> bytes:
    """The fitted garment with the photo atlas as its only material.

    With `lining` the inside is plain cloth instead of the other side's photo
    showing through the neckline (needs faces wound outwards).
    """
    corners = np.round(uv.reshape(-1, 2), 6)
    keys = np.column_stack([fitted.welded_faces.ravel(), corners])
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    ids = unique[:, 0].astype(int)
    points = fitted.welded_vertices
    smooth = trimesh.Trimesh(points, fitted.welded_faces, process=False).vertex_normals
    material = trimesh.visual.material.PBRMaterial(
        name="foto",
        baseColorTexture=Image.fromarray(atlas),
        doubleSided=not lining,
        metallicFactor=0.0,
        roughnessFactor=0.9,
    )
    vertices, faces, normals, coords = points[ids], index.reshape(-1, 3), smooth[ids], unique[:, 1:]
    if lining:
        # A strip of the cloth's usual colour, slightly darker, added to the atlas.
        height, width = atlas.shape[:2]
        at = np.clip((coords * [width - 1, height - 1]).astype(int), 0, [width - 1, height - 1])
        cloth = np.median(atlas[height - 1 - at[:, 1], at[:, 0]], axis=0) * 0.8
        strip = np.tile(cloth.astype(np.uint8), (height, 16, 1))
        material.baseColorTexture = Image.fromarray(np.concatenate([atlas, strip], axis=1))
        coords = coords * [width / (width + 16), 1.0]
        count = len(vertices)
        vertices = np.concatenate([vertices, vertices])
        faces = np.concatenate([faces, faces[:, ::-1] + count])
        normals = np.concatenate([normals, -normals])
        coords = np.concatenate([coords, np.tile([(width + 8) / (width + 16), 0.5], (count, 1))])
    mesh = trimesh.Trimesh(
        vertices,
        faces,
        vertex_normals=normals,  # no shading crease along the photo seam
        visual=trimesh.visual.TextureVisuals(uv=coords, material=material),
        process=False,
    )
    return bytes(trimesh.Scene({"prenda": mesh}).export(file_type="glb", include_normals=True))


def photo_garment(source_scenes, fitted_scene, segment_garment, front: bytes, back: bytes, colors,
                  hold_neck: bool = False):
    """GLB of the fitted garment wearing the photos, plus the two cut previews.

    `source_scenes` yields the uploaded mesh at each refinement it may have had.
    """
    fitted = from_scene(fitted_scene)
    for scene in source_scenes:
        source = from_scene(scene)
        match = match_faces(source, fitted)
        if match is not None:
            break
    else:
        raise PhotoError("La prenda guardada no coincide con su malla; vuelve a simularla.")
    segmentation = segment_garment(source)
    atlas, uv, previews = cut_photos(
        source, segmentation, load_photo(front), load_photo(back), colors, hold_neck
    )
    return textured_glb(fitted, atlas, uv[match[..., 0], match[..., 1]], hold_neck), previews
