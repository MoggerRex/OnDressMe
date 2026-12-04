import math
from functools import lru_cache

import cv2
import mediapipe as mp
import numpy as np
from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.services.colorimetry.rules import decide

# MediaPipe >= 0.10.30 eliminó `mp.solutions`; se usa la Tasks API (FaceDetector).
MIN_DETECTION_CONFIDENCE = 0.6
MAX_SIDE = 960  # px del lado largo con el que se analiza (más grande no aporta y tarda más)
MIN_FACE_WIDTH = 60  # px: más chico no deja medir la piel
MIN_FACE_WIDTH_FOR_EYES = 110  # px: más chico no se distingue el iris

# Calibración de la temperatura de la piel (tono en LAB: atan2(b*, a*)). Con fotos de celular, pieles de aspecto dorado o
# cobrizo caen alrededor de 48-52° (las mejillas rojizas bajan el ángulo); las rosadas claras, hacia 35-42°; las
# amarillas u oliva, por encima de 58°. El centro es 48° (se ajustó con una foto real de piel cobriza, a 47°, que el
# ángulo viejo trataba como fría) y la temperatura de la foto pesa poco en las reglas: el ángulo solo no basta
# (depende de la cámara, el rubor y la luz).
SKIN_HUE_CENTER = 48.0
SKIN_HUE_SCALE = 9.0


@lru_cache(maxsize=1)
def _face_detector():
    from mediapipe.tasks.python import BaseOptions, vision

    model_path = settings.face_detector_model
    if not model_path.is_file():
        raise HTTPException(
            status_code=503,
            detail=f"Modelo de detección facial no encontrado: {model_path}",
        )
    options = vision.FaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(model_path)),
        min_detection_confidence=MIN_DETECTION_CONFIDENCE,
    )
    return vision.FaceDetector.create_from_options(options)


def _detect_face(rgb_img: np.ndarray) -> dict | None:
    """Primer rostro: caja en píxeles (xmin, ymin, w, h), puntos clave en píxeles y confianza, o None.

    Puntos clave de BlazeFace (en este orden): ojo derecho, ojo izquierdo, punta de la nariz, centro de la boca y los dos
    oídos. "Derecho" es el del sujeto, que en la imagen queda a la izquierda.
    """
    height, width = rgb_img.shape[:2]
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb_img))
    result = _face_detector().detect(image)
    if not result.detections:
        return None
    detection = result.detections[0]
    box = detection.bounding_box
    keypoints = [(k.x * width, k.y * height) for k in (detection.keypoints or [])]
    score = detection.categories[0].score if detection.categories else 1.0
    return {
        "box": (box.origin_x, box.origin_y, box.width, box.height),
        "keypoints": keypoints,
        "score": float(score),
    }


def _decode(contents: bytes) -> np.ndarray:
    if len(contents) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"La imagen pesa más de {settings.max_upload_mb} MB.",
        )
    img = cv2.imdecode(np.frombuffer(contents, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="No se pudo decodificar la imagen.")
    scale = MAX_SIDE / max(img.shape[:2])
    if scale < 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return img


def _white_balance(bgr_u8: np.ndarray) -> tuple[np.ndarray, list[float], bool]:
    """Corrige un poco el tinte de la luz usando lo más claro y casi neutro de la foto (pared, fondo).

    Solo una corrección moderada (máx. ±8% por canal): una foto con luz amarilla o azul no debe cambiar el subtono.
    Devuelve la imagen en float 0-1 (BGR), las ganancias aplicadas (B, G, R) y si había algo neutro de referencia (sin
    referencia la luz es desconocida y el análisis tiene menos confianza).
    """
    img = bgr_u8.astype(np.float32) / 255.0
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    near_white = (lab[..., 0] > 60) & (chroma < 14)
    if near_white.mean() < 0.02:
        return img, [1.0, 1.0, 1.0], False
    brightest = near_white & (lab[..., 0] >= np.percentile(lab[..., 0][near_white], 70))
    reference = img[brightest].mean(axis=0)
    gains = np.clip(reference.mean() / np.maximum(reference, 1e-3), 0.92, 1.08)
    return np.clip(img * gains, 0, 1), [float(g) for g in gains], True


def _lab_to_hex(lab: np.ndarray) -> str:
    bgr = cv2.cvtColor(np.array([[lab]], dtype=np.float32), cv2.COLOR_LAB2BGR)[0, 0]
    r, g, b = (int(round(float(np.clip(c, 0, 1)) * 255)) for c in (bgr[2], bgr[1], bgr[0]))
    return f"#{r:02x}{g:02x}{b:02x}"


def _hue(lab: np.ndarray) -> float:
    return math.degrees(math.atan2(float(lab[2]), float(lab[1])))


def _rect(shape: tuple[int, ...], cx: float, cy: float, half_w: float, half_h: float) -> tuple[int, int, int, int]:
    height, width = shape[:2]
    return (
        int(max(0, cx - half_w)),
        int(max(0, cy - half_h)),
        int(min(width, cx + half_w)),
        int(min(height, cy + half_h)),
    )


def _pixels(lab: np.ndarray, rects: list[tuple[int, int, int, int]], mask: np.ndarray | None = None) -> np.ndarray:
    chunks = []
    for x0, y0, x1, y1 in rects:
        if x1 <= x0 or y1 <= y0:
            continue
        block = lab[y0:y1, x0:x1].reshape(-1, 3)
        if mask is not None:
            block = block[mask[y0:y1, x0:x1].reshape(-1)]
        chunks.append(block)
    return np.concatenate(chunks) if chunks else np.empty((0, 3), dtype=np.float32)


def _eye_points(face: dict) -> tuple[tuple[float, float], tuple[float, float]]:
    keypoints = face["keypoints"]
    if len(keypoints) >= 2:
        return keypoints[0], keypoints[1]
    x, y, w, h = face["box"]  # sin puntos clave: posición típica de los ojos dentro de la caja
    return (x + 0.3 * w, y + 0.38 * h), (x + 0.7 * w, y + 0.38 * h)


# Pañuelos virtuales: los mismos colores de la prueba del video (blanco, negro y fucsia contra beige, marrón y naranja) y
# su temperatura (-1 = muy fría, +1 = muy cálida).
DRAPES = {
    "cool": [("White", "#f8f8f8", -0.4), ("Black", "#2d2a2d", -0.6), ("Fuchsia", "#e4278c", -1.0)],
    "warm": [("Beige", "#d8c3a0", 0.6), ("Brown", "#7a5236", 0.8), ("Orange", "#d3742e", 1.0)],
}


def virtual_drape(skin_pixels: np.ndarray) -> dict:
    """Automatiza la prueba de los pañuelos del video: ¿con qué grupo de colores armoniza más tu piel?

    Cada píxel de piel de las mejillas y la frente se compara con cada pañuelo: cuanto más cerca esté su temperatura (en
    LAB, de más rosada a más dorada) de la del pañuelo, más armoniza. Se promedia por pañuelo y por grupo. Es una
    simulación: usa la misma piel que ya midió la foto, pero repartida píxel por píxel, así que es menos sensible a una
    mejilla con brillo o rubor. No sustituye ver la tela real sobre la cara.
    """
    hues = np.degrees(np.arctan2(skin_pixels[:, 2], skin_pixels[:, 1]))
    temperature = np.tanh((hues - SKIN_HUE_CENTER) / 6.0)  # cada píxel de la piel, de -1 (rosada) a +1 (dorada)
    result: dict = {}
    for group, drapes in DRAPES.items():
        scores = []
        for name, hex_color, drape_temperature in drapes:
            harmony = float(1.0 - np.mean(np.abs(temperature - drape_temperature)) / 2.0)
            scores.append({"name": name, "hex": hex_color, "harmony": round(harmony, 3)})
        result[group] = {"drapes": scores, "harmony": round(float(np.mean([d["harmony"] for d in scores])), 3)}
    difference = result["warm"]["harmony"] - result["cool"]["harmony"]
    result["score"] = round(float(np.clip(difference / 0.7, -1, 1)), 3)  # + = armoniza más con los cálidos
    result["preferred"] = "warm" if result["score"] > 0 else "cool"
    return result


def _skin_features(lab: np.ndarray, ycc: np.ndarray, face: dict) -> dict | None:
    (rx, ry), (lx, ly) = _eye_points(face)
    dist = math.hypot(lx - rx, ly - ry) or face["box"][2] * 0.4
    mid_x, mid_y = (rx + lx) / 2, (ry + ly) / 2
    # Dos mejillas (debajo de cada ojo, un poco hacia afuera) y la frente entre las cejas.
    rects = [
        _rect(lab.shape, rx + (rx - mid_x) * 0.15, ry + 0.62 * dist, 0.22 * dist, 0.16 * dist),
        _rect(lab.shape, lx + (lx - mid_x) * 0.15, ly + 0.62 * dist, 0.22 * dist, 0.16 * dist),
        _rect(lab.shape, mid_x, mid_y - 0.75 * dist, 0.30 * dist, 0.10 * dist),
    ]
    # Solo píxeles de piel (rango típico en YCrCb): deja fuera barba, cabello, sombras duras y fondo.
    cr, cb = ycc[..., 1], ycc[..., 2]
    skin_mask = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
    pixels = _pixels(lab, rects, skin_mask)
    if len(pixels) < 60:
        pixels = _pixels(lab, rects)
    if len(pixels) < 20:
        return None
    # Sin brillos ni sombras: queda el tramo central de luminosidad.
    low, high = np.percentile(pixels[:, 0], [15, 85])
    core = pixels[(pixels[:, 0] >= low) & (pixels[:, 0] <= high)]
    median = np.median(core if len(core) else pixels, axis=0)
    hue = _hue(median)
    return {
        "hex": _lab_to_hex(median),
        "lab": [round(float(v), 2) for v in median],
        "lightness": round(float(median[0]), 2),
        "hue": round(hue, 2),
        "warmth": round(float(np.clip((hue - SKIN_HUE_CENTER) / SKIN_HUE_SCALE, -1, 1)), 3),
        "drape": virtual_drape(core if len(core) else pixels),
    }


def _eye_features(lab: np.ndarray, face: dict) -> dict | None:
    (rx, ry), (lx, ly) = _eye_points(face)
    dist = math.hypot(lx - rx, ly - ry)
    if dist <= 0:
        return None
    rings = []
    for cx, cy in ((rx, ry), (lx, ly)):
        x0, y0, x1, y1 = _rect(lab.shape, cx, cy, 0.1 * dist, 0.1 * dist)
        if x1 <= x0 or y1 <= y0:
            continue
        ys, xs = np.mgrid[y0:y1, x0:x1]
        radius = np.hypot(xs - cx, ys - cy)
        ring = (radius >= 0.05 * dist) & (radius <= 0.095 * dist)  # el iris, sin la pupila
        block = lab[y0:y1, x0:x1][ring]
        rings.append(block)
    pixels = np.concatenate(rings) if rings else np.empty((0, 3), dtype=np.float32)
    pixels = pixels[(pixels[:, 0] < 88) & (pixels[:, 0] > 6)]  # sin reflejos ni pestañas
    reliable = len(pixels) >= 20 and face["box"][2] >= MIN_FACE_WIDTH_FOR_EYES
    if len(pixels) < 5:
        return None
    median = np.median(pixels, axis=0)
    chroma = float(np.hypot(median[1], median[2]))
    # Del video: aureola grisácea = frío; dorada, marrón o amarillenta = cálido. Un iris muy oscuro casi sin color puede
    # ser café oscuro o negro y en foto no se distingue: no suma a ninguno de los dos lados (sí a la profundidad).
    if chroma < 8:
        warmth = -0.7 if median[0] >= 40 else 0.0
    else:
        warmth = float(np.clip((float(median[2]) - 6.0) / 8.0, -1, 1))
    return {
        "hex": _lab_to_hex(median),
        "lightness": round(float(median[0]), 2),
        "warmth": round(warmth, 3),
        "reliable": bool(reliable),
    }


def _hair_features(lab: np.ndarray, face: dict, skin: dict | None) -> dict | None:
    """Color del cabello: desde arriba de las cejas se sube por varias columnas hasta que la piel deja de ser piel (la
    línea del cabello o el flequillo) y se mide el cabello justo arriba de ahí. Así no se confunde con el fondo."""
    if skin is None:
        return None
    (rx, ry), (lx, ly) = _eye_points(face)
    dist = math.hypot(lx - rx, ly - ry)
    mid_x, mid_y = (rx + lx) / 2, (ry + ly) / 2
    height, width = lab.shape[:2]
    y_start = int(mid_y - 0.35 * dist)  # justo arriba de las cejas
    if y_start < 8:
        return None  # la foto está cortada casi a la altura de las cejas
    skin_lab = np.array(skin["lab"], dtype=np.float32)

    samples = []
    for offset in np.linspace(-0.45, 0.45, 7):
        x = int(np.clip(mid_x + offset * dist, 0, width - 1))
        column = lab[:y_start, max(0, x - 3): min(width, x + 4)].mean(axis=1)  # (filas, 3): promedio de 7 px de ancho
        differs = np.linalg.norm(column - skin_lab, axis=1) > 22
        run, boundary = 0, None
        for y in range(y_start - 1, -1, -1):  # de las cejas hacia arriba
            run = run + 1 if differs[y] else 0
            if run >= 3:
                boundary = y + 2  # la fila más baja del cabello
                break
        if boundary is None:
            continue
        top, bottom = max(0, int(boundary - 0.30 * dist)), max(0, int(boundary - 0.04 * dist))
        if bottom - top >= 3:
            samples.append(lab[top:bottom, max(0, x - 3): min(width, x + 4)].reshape(-1, 3))
    if len(samples) < 3:
        return None  # sin línea del cabello a la vista (calvo, gorra, foto cortada)

    pixels = np.concatenate(samples)
    # Cerca de la línea del cabello caen sombras sobre la frente: se queda el 40% más oscuro, que es el cabello.
    pixels = pixels[np.argsort(pixels[:, 0])][: max(20, int(len(pixels) * 0.4))]
    median = np.median(pixels, axis=0)
    chroma = float(np.hypot(median[1], median[2]))
    spread = float(np.std(pixels[:, 0]))
    background_like = median[0] > 88 and chroma < 8  # pared o cielo claro y liso
    skin_like = float(np.linalg.norm(median - skin_lab)) < 15
    reliable = not (background_like or skin_like) and spread < 22
    warmth = float(np.clip((float(median[2]) - 9.0) / 8.0, -1, 1)) if chroma >= 5 else 0.0
    return {
        "hex": _lab_to_hex(median),
        "lightness": round(float(median[0]), 2),
        "warmth": round(warmth, 3),
        "reliable": bool(reliable),
    }


async def analyze_photo(upload_file: UploadFile) -> dict:
    """Mide en la foto lo que se puede medir: piel, ojos y cabello. No decide nada (eso lo hacen las reglas)."""
    img = _decode(await upload_file.read())
    height, width = img.shape[:2]

    face = _detect_face(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if face is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "No se detectó un rostro claro en la imagen. Por favor, asegúrate"
                " de subir un primer plano de tu cara con buena iluminación y sin"
                " obstrucciones."
            ),
        )
    if face["box"][2] < MIN_FACE_WIDTH or face["box"][3] < MIN_FACE_WIDTH:
        raise HTTPException(
            status_code=422,
            detail="La foto está muy alejada. Acércate más a la cámara.",
        )

    balanced, gains, white_reference = _white_balance(img)
    lab = cv2.cvtColor(balanced, cv2.COLOR_BGR2LAB)
    ycc = cv2.cvtColor((balanced * 255).astype(np.uint8), cv2.COLOR_BGR2YCrCb)

    skin = _skin_features(lab, ycc, face)
    if skin is None:
        raise HTTPException(
            status_code=422,
            detail="No se pudo leer el tono de tu piel. Prueba con una foto con más luz y sin sombras en la cara.",
        )

    warnings = []
    if skin["lightness"] < 25:
        warnings.append("dark_photo")
    elif skin["lightness"] > 92:
        warnings.append("bright_photo")
    if face["box"][2] < MIN_FACE_WIDTH_FOR_EYES:
        warnings.append("small_face")

    eyes = _eye_features(lab, face)
    hair = _hair_features(lab, face, skin)
    if hair is None or not hair["reliable"]:
        warnings.append("hair_not_visible")

    # Lo que no se pudo leer bien y la app le confirma a la persona al terminar el formulario.
    missing = []
    if eyes is None or not eyes["reliable"]:
        missing.append("eyes")
    if hair is None or not hair["reliable"]:
        missing.append("hair")
    if "dark_photo" in warnings or "bright_photo" in warnings:
        missing.append("skin_tone")

    return {
        "missing": missing,
        "face": {
            "box": [int(v) for v in face["box"]],
            "confidence": round(face["score"], 3),
            "image_size": [int(width), int(height)],
        },
        "skin": skin,
        "eyes": eyes,
        "hair": hair,
        "lighting": {"white_balance_gains": [round(g, 3) for g in gains], "white_reference": white_reference},
        "warnings": warnings,
    }


async def analyze_face_colorimetry(upload_file: UploadFile, answers: dict | None = None) -> dict:
    """Foto + respuestas (opcionales) -> resultado completo, en una sola llamada."""
    return decide(await analyze_photo(upload_file), answers)
