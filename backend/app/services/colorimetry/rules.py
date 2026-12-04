"""Reglas de colorimetría: de las medidas de la foto y las respuestas del formulario a subtono y estación.

Siguen el documento "Colorimetría personal: subtonos y estaciones":
  Paso 1, subtono: varias pruebas (pañuelos, venas, pecas, bronceado, canas, ojos, piel) y ninguna decide sola; aquí cada
          una es un voto con peso. Si ninguno predomina, el resultado es neutro (añadido: el video no lo desarrolla).
  Paso 2, estación: cálido -> primavera (rasgos claros) u otoño (oscuros); frío -> verano (claros) o invierno (oscuros).

Todo es puro (sin imágenes), para poder probarlo con números.
"""

from dataclasses import dataclass

from app.services.colorimetry.palettes import (
    MAKEUP_FOUNDATION,
    EYE_HEX,
    HAIR_HEX,
    LEANING_DESCRIPTION,
    NEUTRAL,
    NEUTRAL_DESCRIPTION,
    SEASON_BY_UNDERTONE_AND_DEPTH,
    SEASONS,
    UNDERTONE_KEY,
    UNDERTONE_NAME,
)
from app.services.colorimetry.variants import VARIANTS, avoid_note, best_color_for, closest_variants, colors

# Subtono según la puntuación de temperatura (-1 frío ... +1 cálido):
#   |puntuación| < BALANCED_BAND: neutro equilibrado (ningún lado predomina).
#   < LEANING_BAND: neutro que se inclina (neutral-cálido o neutral-frío): se da la estación de ese lado y la del otro
#                   como alternativa. Es lo que pasa cuando las señales se contradicen (p. ej. venas verdes y bronceado mate).
#   si no: cálido o frío claro.
BALANCED_BAND = 0.05
LEANING_BAND = 0.30
# Prueba de pañuelos: por debajo de esta diferencia los dos grupos se consideran empatados (la explicación y la etiqueta
# de la interfaz salen de este mismo veredicto, para que no se contradigan).
DRAPE_TOLERANCE = 0.2
# L* aproximado del cabello natural según la respuesta del formulario.
HAIR_LIGHTNESS = {"black": 15.0, "dark_brown": 28.0, "light_brown": 45.0, "blonde": 68.0, "red": 45.0}
# Color de ojos confirmado por la persona: temperatura de la aureola (video: gris o negra = frío; dorada, marrón o
# amarillenta = cálido), profundidad (-1 claros, +1 oscuros) y L* aproximado.
EYE_WARMTH = {"black": -0.6, "brown": 0.8, "hazel": 1.0, "green": 0.2, "blue": -0.8, "gray": -1.0}
EYE_DEPTH = {"black": 1.0, "brown": 0.8, "hazel": 0.2, "green": -0.3, "blue": -0.8, "gray": -0.6}
EYE_LIGHTNESS = {"black": 12.0, "brown": 28.0, "hazel": 40.0, "green": 48.0, "blue": 55.0, "gray": 60.0}
# Tono de piel confirmado por la persona (solo si la foto salió muy oscura o muy clara).
SKIN_TONE_DEPTH = {"very_fair": -1.0, "fair": -0.6, "medium": 0.0, "tan_olive": 0.5, "deep": 1.0}
# Cabello natural -> profundidad (-1 rasgos claros, +1 oscuros).
HAIR_DEPTH = {"black": 1.0, "dark_brown": 0.8, "light_brown": -0.1, "blonde": -1.0, "red": -0.2}


def clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class Vote:
    source: str
    value: float  # -1 = frío / rasgos claros, +1 = cálido / rasgos oscuros
    weight: float
    text: str


def _leans(value: float) -> str:
    if value > 0.25:
        return "warm"
    if value < -0.25:
        return "cool"
    return "neutral"


def _weighted(votes: list[Vote]) -> tuple[float, float]:
    total = sum(v.weight for v in votes)
    if total <= 0:
        return 0.0, 0.0
    return sum(v.value * v.weight for v in votes) / total, total


def _get(data: dict | None, *path, default=None):
    node = data
    for key in path:
        if not isinstance(node, dict):
            return default
        node = node.get(key)
        if node is None:
            return default
    return node


def undertone_votes(features: dict, answers: dict) -> list[Vote]:
    votes: list[Vote] = []

    # Foto: tono de la piel (en LAB, más amarillo = más cálido) con la luz corregida.
    skin_warmth = _get(features, "skin", "warmth")
    if skin_warmth is not None:
        value = clamp(float(skin_warmth))
        text = (
            "Your skin in the photo reads warm (more yellow)." if value > 0.25
            else "Your skin in the photo reads cool (more pink or blue)." if value < -0.25
            else "Your skin in the photo sits between warm and cool."
        )
        votes.append(Vote("photo-skin", value, 1.0, text))

    # Foto: pañuelos virtuales (la prueba del video, hecha por código con la piel de la cara).
    drape = _get(features, "skin", "drape")
    if drape and "score" in drape:
        value = clamp(float(drape["score"]))
        votes.append(Vote(
            "virtual-drape", value, 0.5,
            "In a virtual drape test, your skin harmonizes more with beige, brown and orange (warm)." if value > DRAPE_TOLERANCE
            else "In a virtual drape test, your skin harmonizes more with white, black and fuchsia (cool)." if value < -DRAPE_TOLERANCE
            else "In a virtual drape test, your skin harmonizes about the same with both groups of colors.",
        ))

    # Aureola del ojo. Del video: grisácea o negra = frío; dorada, marrón o amarillenta = cálido. Si la foto no la leyó
    # bien, cuenta lo que la persona confirmó.
    eye_color = answers.get("eye_color")
    if eye_color in EYE_WARMTH:
        value = EYE_WARMTH[eye_color]
        votes.append(Vote(
            "eyes", value, 0.5,
            "Your eye ring is golden or brown (warm)." if value > 0.25
            else "Your eye ring is gray, blue or black (cool)." if value < -0.25
            else "Your eye color doesn't point clearly either way.",
        ))
    elif _get(features, "eyes", "reliable"):
        value = clamp(float(_get(features, "eyes", "warmth", default=0.0)))
        text = (
            "The ring of your eyes looks golden or brown (warm)." if value > 0.25
            else "The ring of your eyes looks gray, blue or black (cool)." if value < -0.25
            else "Your eye color doesn't point clearly either way."
        )
        if abs(value) > 0.25:  # un iris oscuro sin color no dice nada de la temperatura: no vota
            votes.append(Vote("photo-eyes", value, 0.5, text))

    # Foto: reflejos del cabello (dorados = cálido, cenizos = frío); solo si se vio claro.
    if _get(features, "hair", "reliable") and answers.get("hair_color") in (None, "unsure"):
        value = clamp(float(_get(features, "hair", "warmth", default=0.0)))
        if abs(value) > 0.25:
            votes.append(Vote(
                "photo-hair", value, 0.4,
                "Your hair has golden highlights (warm)." if value > 0 else "Your hair has ashy tones (cool).",
            ))

    veins = answers.get("veins")
    if veins == "green":
        votes.append(Vote("veins", 1.0, 1.2, "You said your veins look greenish (warm)."))
    elif veins == "blue":
        votes.append(Vote("veins", -1.0, 1.2, "You said your veins look bluish (cool)."))
    elif veins == "mixed":
        votes.append(Vote("veins", 0.0, 1.0, "Your veins look a bit of both, which points to neutral."))

    tan = answers.get("tan_color")
    if tan == "golden":
        votes.append(Vote("tan", 1.0, 1.0, "You tan to a bright, golden color (warm)."))
    elif tan == "matte":
        votes.append(Vote("tan", -1.0, 1.0, "Your tan is matte or muted (cool)."))
    elif tan == "none":
        votes.append(Vote("tan", -0.7, 1.0, "Your skin barely picks up color in the sun (cool)."))

    freckles = answers.get("freckles")
    if freckles in ("dark_brown", "light_orange"):
        votes.append(Vote("freckles", 1.0, 0.6, "Freckles usually go with a warm undertone."))

    grey = answers.get("grey_hair")
    if grey == "early":
        votes.append(Vote("grey-hair", -1.0, 0.5, "Gray hair that showed up early usually goes with a cool undertone."))
    elif grey == "late":
        votes.append(Vote("grey-hair", 1.0, 0.5, "Gray hair that showed up late usually goes with a warm undertone."))

    scarves = answers.get("scarves")
    if scarves == "cool":
        votes.append(Vote("scarves", -1.0, 1.6, "White, black and fuchsia suit you best (cool)."))
    elif scarves == "warm":
        votes.append(Vote("scarves", 1.0, 1.6, "Beige, brown and orange suit you best (warm)."))
    elif scarves == "both":
        votes.append(Vote("scarves", 0.0, 1.0, "Both groups of colors look similar on you, which points to neutral."))

    return votes


def depth_votes(features: dict, answers: dict) -> list[Vote]:
    """Rasgos claros (-1) u oscuros (+1): cabello, ojos, reacción al sol, piel, pecas."""
    votes: list[Vote] = []

    hair = answers.get("hair_color")
    if hair in HAIR_DEPTH:
        value = HAIR_DEPTH[hair]
        votes.append(Vote("hair", value, 1.2, "Your natural hair is darker." if value > 0 else "Your natural hair is lighter."))
    elif _get(features, "hair", "reliable"):
        value = clamp((48.0 - float(_get(features, "hair", "lightness", default=48.0))) / 20.0)
        votes.append(Vote("photo-hair", value, 0.7, "Your hair in the photo is dark." if value > 0 else "Your hair in the photo is light."))

    eye_color = answers.get("eye_color")
    if eye_color in EYE_DEPTH:
        value = EYE_DEPTH[eye_color]
        votes.append(Vote("eyes", value, 0.8, "Your eyes are dark." if value > 0 else "Your eyes are light."))
    elif _get(features, "eyes", "reliable"):
        value = clamp((43.0 - float(_get(features, "eyes", "lightness", default=43.0))) / 11.0)
        votes.append(Vote("photo-eyes", value, 0.8, "Your eyes are dark." if value > 0 else "Your eyes are light."))

    sun = answers.get("sun_reaction")
    if sun == "tans_fast":
        votes.append(Vote("sun", 1.0, 1.2, "You tan quickly and deeply (deeper features)."))
    elif sun == "tans_some":
        votes.append(Vote("sun", 0.0, 0.6, "You tan a little in the sun."))
    elif sun == "burns":
        votes.append(Vote("sun", -1.0, 1.2, "You burn and turn red without picking up much color (lighter features)."))

    skin_tone = answers.get("skin_tone")
    skin_lightness = _get(features, "skin", "lightness")
    if skin_tone in SKIN_TONE_DEPTH:
        value = SKIN_TONE_DEPTH[skin_tone]
        votes.append(Vote("skin-tone", value, 0.8, "Your skin is on the deeper side." if value > 0 else "Your skin is on the lighter side."))
    elif skin_lightness is not None:
        value = clamp((62.0 - float(skin_lightness)) / 14.0)
        votes.append(Vote("photo-skin", value, 0.25, "Your skin is on the deeper side." if value > 0 else "Your skin is on the lighter side."))

    freckles = answers.get("freckles")
    if freckles == "dark_brown":
        votes.append(Vote("freckles", 0.6, 0.5, "Dark brown freckles point to the deeper (autumn) side."))
    elif freckles == "light_orange":
        votes.append(Vote("freckles", -0.6, 0.5, "Light, orange freckles point to the lighter (spring) side."))

    return votes


def contrast_level(features: dict, answers: dict) -> tuple[str, float | None]:
    """Contraste entre la piel y lo más oscuro de los rasgos (cabello u ojos), en L* (0-100)."""
    skin = _get(features, "skin", "lightness")
    if skin is None:
        return "Medio", None

    darkest = []
    hair = answers.get("hair_color")
    if hair in HAIR_LIGHTNESS:
        darkest.append(HAIR_LIGHTNESS[hair])
    elif _get(features, "hair", "reliable"):
        darkest.append(float(_get(features, "hair", "lightness", default=50.0)))
    if answers.get("eye_color") in EYE_LIGHTNESS:
        darkest.append(EYE_LIGHTNESS[answers["eye_color"]])
    elif _get(features, "eyes", "reliable"):
        darkest.append(float(_get(features, "eyes", "lightness", default=50.0)))
    if not darkest:
        return "Medio", None

    diff = float(skin) - min(darkest)
    if diff >= 38:
        return "Alto", diff
    if diff >= 22:
        return "Medio", diff
    return "Suave / Bajo", diff


def _confidence(score: float, total_weight: float, strength: str, features: dict, u_votes: list[Vote]) -> tuple[float, str]:
    """Qué tan seguro es el resultado: más evidencia y más claridad suben; luz desconocida y señales contradictorias bajan."""
    evidence = min(1.0, total_weight / 6.0)
    clarity = {"clear": min(1.0, 0.5 + abs(score)), "leaning": 0.7, "balanced": 0.6}[strength]
    value = evidence * clarity
    if _get(features, "lighting", "white_reference") is False:
        value *= 0.85  # sin nada neutro en la foto no se sabe de qué color era la luz
    warm = sum(v.weight for v in u_votes if v.value > 0.25)
    cool = sum(v.weight for v in u_votes if v.value < -0.25)
    total = warm + cool
    if total > 0 and min(warm, cool) / total >= 0.35:
        value *= 0.85  # las señales se contradicen
    value = round(value, 2)
    label = "high" if value >= 0.65 else "medium" if value >= 0.4 else "low"
    return value, label


def _detected(features: dict, answers: dict) -> dict:
    """Piel, cabello y ojos para mostrar. Lo que la foto no leyó bien sale de lo que la persona confirmó (`confirmed`)."""
    hair = _get(features, "hair", "hex") if _get(features, "hair", "reliable") else None
    eyes = _get(features, "eyes", "hex") if _get(features, "eyes", "reliable") else None
    confirmed = []
    if hair is None and answers.get("hair_color") in HAIR_HEX:
        hair = HAIR_HEX[answers["hair_color"]]
        confirmed.append("hair")
    if answers.get("eye_color") in EYE_HEX:
        eyes = EYE_HEX[answers["eye_color"]]
        confirmed.append("eyes")
    return {"skin": _get(features, "skin", "hex"), "hair": hair, "eyes": eyes, "confirmed": confirmed}


def _drape_with_verdict(drape: dict | None) -> dict | None:
    """Añade el veredicto con tolerancia: 'warm', 'cool' o 'balanced'. `preferred` se alinea con él."""
    if not drape or "score" not in drape:
        return drape
    score = float(drape["score"])
    verdict = "warm" if score > DRAPE_TOLERANCE else "cool" if score < -DRAPE_TOLERANCE else "balanced"
    return {**drape, "verdict": verdict, "preferred": verdict}


RULES_VERSION = "2026.12"  # cambia si cambian las reglas: los resultados guardados indican con cuál se calcularon


def appearance(variant_key: str, strength: str, lean: str, u_score: float, d_score: float, chroma: float) -> dict:
    """Paleta, colores a evitar, maquillaje y descripción a partir de la variante y las puntuaciones.

    Lo usan decide() y los resultados guardados (que no guardan la foto ni los colores detectados).
    """
    variant = VARIANTS[variant_key]
    season_key = variant["season"]
    season = SEASONS[season_key]
    depth = "deep" if variant["depth"] > 0 else "light"

    if strength == "balanced":
        palette = NEUTRAL["palette"]
        best_name = NEUTRAL["signature"]
        avoid = NEUTRAL["avoid"]
        description = NEUTRAL_DESCRIPTION.format(season=variant["name"])
        lips, eyes = NEUTRAL["lips"], NEUTRAL["eyes"]
        foundation_key = "neutral"
        undertone_name = UNDERTONE_NAME["neutral"]
    else:
        palette = colors(variant["palette"])
        best_name = variant["signature"]
        avoid = colors(VARIANTS[variant["opposite"]]["palette"])
        lips, eyes = variant["lips"], variant["eyes"]
        if strength == "leaning":
            description = LEANING_DESCRIPTION.format(lean=lean, season_text=variant["description"])
            foundation_key = f"neutral_{lean}"
            undertone_name = f"Neutral-{lean}"
        else:
            description = variant["description"]
            foundation_key = lean
            undertone_name = UNDERTONE_NAME[lean]
    if strength == "balanced":
        best = next(color for color in palette if color["name"] == best_name)
        best_note = "A balanced color from your neutral palette. Start here when you are unsure."
        avoid_text = "Very intense colors on either extreme can overpower you."
    else:
        # Del color más representativo de la variante al que más se acerca a esta persona (temperatura, profundidad, intensidad).
        best = best_color_for(palette, clamp(u_score * 2.0), d_score, chroma)
        best_note = f"The color in your {variant['name']} palette closest to your warmth, depth and intensity. Start here when you are unsure."
        avoid_text = avoid_note(variant["name"])

    makeup = dict(MAKEUP_FOUNDATION[foundation_key])
    makeup["lips"] = lips
    makeup["eyes"] = eyes
    return {
        "season": season_key,
        "season_name": season["name"],
        "variant": variant_key,
        "variant_name": variant["name"],
        "traits": {"depth": variant["depth_label"], "chroma": variant["chroma_label"]},
        "undertone": UNDERTONE_KEY["neutral" if strength != "clear" else lean],
        "undertone_name": undertone_name,
        "undertone_strength": strength,
        "depth": depth,
        "description": description,
        "best_color": best,
        "best_color_note": best_note,
        "avoid_note": avoid_text,
        "palette": palette,
        "avoid": avoid,
        "makeup": makeup,
    }


def decide(features: dict, answers: dict | None = None) -> dict:
    """Devuelve el resultado completo de colorimetría."""
    answers = {k: v for k, v in (answers or {}).items() if v is not None}
    features = features or {}

    u_votes = undertone_votes(features, answers)
    u_score, u_weight = _weighted(u_votes)
    d_votes = depth_votes(features, answers)
    d_score, d_weight = _weighted(d_votes)

    lean = "warm" if u_score >= 0 else "cool"
    strength = "balanced" if abs(u_score) < BALANCED_BAND else "leaning" if abs(u_score) < LEANING_BAND else "clear"
    neutral = strength != "clear"  # neutro: equilibrado o inclinado hacia un lado

    contrast, contrast_diff = contrast_level(features, answers)
    # Tres dimensiones independientes (temperatura, profundidad, intensidad) -> la variante más cercana de las 12.
    # La intensidad se estima con el contraste entre piel y rasgos oscuros: mucho contraste = colores vivos.
    chroma = clamp((contrast_diff - 30.0) / 12.0) if contrast_diff is not None else 0.0
    ranking = closest_variants(clamp(u_score * 2.0), d_score, chroma)
    variant_key, best_dist = ranking[0]
    margin = ranking[1][1] - best_dist
    look = appearance(variant_key, strength, lean, u_score, d_score, chroma)

    confidence, confidence_label = _confidence(u_score, u_weight, strength, features, u_votes)
    if margin < 0.08 and confidence_label != "low":
        confidence = round(confidence * 0.9, 2)  # dos variantes casi empatadas
        confidence_label = "high" if confidence >= 0.65 else "medium" if confidence >= 0.4 else "low"

    reasons = [
        {"source": v.source, "text": v.text, "leans": _leans(v.value)}
        for v in sorted(u_votes, key=lambda vote: -vote.weight)
    ]
    reasons += [
        {"source": f"depth-{v.source}", "text": v.text, "leans": "depth"}
        for v in sorted(d_votes, key=lambda vote: -vote.weight)
    ]

    return {
        **look,
        "neutral": neutral,
        "balanced": strength == "balanced",
        "lean": lean,
        "contrast": contrast,
        "detected": _detected(features, answers),
        "reasons": reasons,
        "confidence": confidence,
        "confidence_label": confidence_label,
        "scores": {"undertone": round(u_score, 3), "depth": round(d_score, 3), "chroma": round(chroma, 3)},
        "drape": _drape_with_verdict(_get(features, "skin", "drape")),
        "metrics": {
            "skin_warmth_index": float(_get(features, "skin", "hue", default=0.0)),
            "contrast_index": float(contrast_diff) if contrast_diff is not None else 0.0,
        },
    }
