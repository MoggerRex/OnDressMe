"""Garment photos on a flat chroma-green backdrop, before the rest of the pipeline.

With a busy background (a bed, a tiled floor) DINO sometimes cuts the pattern
pieces badly. ISNet (isnet-general-use, the rembg model) separates the garment
from the background; the garment keeps its original pixels at full opacity and
everything else becomes chroma green, which photo_texture.garment_mask then
reads by colour alone. This used to run in the browser; on a phone it took
minutes (an ~80 MB model download and single-threaded WebAssembly).

Without the model, or if it fails, the photo goes on unchanged: garment_mask
still finds the garment with DINOv2 + GrabCut.
"""
from __future__ import annotations

import io
import logging
import os
import threading
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import binary_fill_holes

logger = logging.getLogger(__name__)

GREEN = (0, 177, 64)
MODEL_SIZE = 1024  # ISNet's input side
PHOTO_SIZE = 1024  # largest side kept (photo_texture.load_photo keeps the same)
FAINT = 24 / 255  # alpha the model still gives to light parts of a garment
SURE = 200 / 255  # alpha of what is surely garment
THIN = 0.012  # share of the photo's short side: thinner strokes (floor grout) are dropped

_lock = threading.Lock()  # one OpenCV network, not thread-safe


def model_path() -> Path:
    configured = os.environ.get("ONDRESSME_GARMENT_MATTING_MODEL")
    return Path(configured) if configured else (
        Path.home() / ".rembg" / "models" / "isnet-general-use" / "isnet-general-use.onnx"
    )


@lru_cache(maxsize=1)
def _network():
    return cv2.dnn.readNetFromONNX(str(model_path()))


def garment_alpha(photo: np.ndarray) -> np.ndarray:
    """ISNet's foreground probability (0-1) for every pixel of an RGB photo."""
    height, width = photo.shape[:2]
    small = cv2.resize(photo, (MODEL_SIZE, MODEL_SIZE), interpolation=cv2.INTER_AREA).astype(np.float32)
    small /= max(float(small.max()), 1.0)
    small -= 0.5
    with _lock:
        network = _network()
        network.setInput(small.transpose(2, 0, 1)[None])
        output = network.forward()[0, 0]
    output = (output - output.min()) / max(float(output.max() - output.min()), 1e-6)
    return cv2.resize(output, (width, height), interpolation=cv2.INTER_LINEAR)


def garment_region(alpha: np.ndarray) -> np.ndarray:
    """The garment from the model's alpha: its faint light parts kept, thin floor lines
    dropped, only what joins the surely-garment part, holes (logos, prints) filled."""
    height, width = alpha.shape
    reach = max(2, round(THIN * min(width, height)))
    kernel = np.ones((2 * reach + 1, 2 * reach + 1), np.uint8)
    faint = (alpha > FAINT).astype(np.uint8)
    opened = cv2.dilate(cv2.erode(faint, kernel), kernel) & faint
    count, labels = cv2.connectedComponents(opened, connectivity=4)
    kept = np.unique(labels[(alpha > SURE) & (opened > 0)])
    garment = np.isin(labels, kept[kept > 0]) if count > 1 else np.zeros_like(faint, bool)
    return binary_fill_holes(garment)


def on_green(contents: bytes) -> bytes:
    """The photo (JPEG) with everything but the garment painted chroma green, or the
    original bytes when that cannot be done."""
    if not model_path().is_file():
        logger.warning("Falta el modelo de recorte %s: se usa la foto original.", model_path())
        return contents
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(contents)))
        image.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
        photo = np.array(image.convert("RGB"))
        garment = garment_region(garment_alpha(photo))
        if not garment.any():
            return contents
        photo[~garment] = GREEN
        buffer = io.BytesIO()
        Image.fromarray(photo).save(buffer, "JPEG", quality=95)
        return buffer.getvalue()
    except Exception:
        logger.exception("No se pudo quitar el fondo; se usa la foto original.")
        return contents


THUMB_SIDE = 320  # largest side of the closet thumbnail
THUMB_MARGIN = 0.10  # white left around the garment, as a share of its largest side


def _shoe_region(photo: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """A shoe from the model's alpha: its biggest piece, holes filled. (garment_region drops
    the white parts of a white shoe: it is made for clothes.)"""
    count, labels, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.5).astype(np.uint8), connectivity=4)
    if count < 2:
        return np.zeros(alpha.shape, bool)
    return binary_fill_holes(labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])))


def white_thumbnail(contents: bytes, shoes: bool = False) -> bytes | None:
    """JPEG thumbnail of the garment cut out of its photo and laid on a white background
    (a design nicety for the closet card: nothing of the 3D pipeline uses it). None when the
    cut-out cannot be made: the caller then keeps the plain photo."""
    if not model_path().is_file():
        return None
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(contents)))
        image.thumbnail((PHOTO_SIZE, PHOTO_SIZE))
        rgba = image.convert("RGBA")
        photo = np.array(rgba.convert("RGB"))
        own = np.array(rgba.getchannel("A"))
        if (own < 250).mean() > 0.05:  # a photo that already comes without background
            region = binary_fill_holes(own > 128)
        else:
            alpha = garment_alpha(photo)
            region = _shoe_region(photo, alpha) if shoes else garment_region(alpha)
        if not region.any():
            return None
        ys, xs = np.where(region)
        top, bottom, left, right = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        pad = round(THUMB_MARGIN * max(bottom - top, right - left))
        soft = cv2.GaussianBlur(region.astype(np.float32), (0, 0), 1.0)[..., None]
        flat = (photo.astype(np.float32) * soft + 255.0 * (1.0 - soft)).astype(np.uint8)
        # Square, with the garment centred: the closet card crops its picture to fill a square,
        # so a wide shoe would lose its toe and heel.
        side = max(bottom - top, right - left) + 2 * pad
        canvas = np.full((side, side, 3), 255, np.uint8)
        y0, x0 = (side - (bottom - top)) // 2, (side - (right - left)) // 2
        canvas[y0 : y0 + bottom - top, x0 : x0 + right - left] = flat[top:bottom, left:right]
        picture = Image.fromarray(canvas)
        picture.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.LANCZOS)
        buffer = io.BytesIO()
        picture.save(buffer, "JPEG", quality=88)
        return buffer.getvalue()
    except Exception:
        logger.exception("No se pudo hacer la miniatura sobre blanco.")
        return None
