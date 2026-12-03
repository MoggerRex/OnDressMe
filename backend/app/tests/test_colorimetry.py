import io
import json
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.colorimetry.rules import decide

client = TestClient(app)


def lab_to_bgr(l_star: float, a_star: float, b_star: float) -> tuple[int, int, int]:
    bgr = cv2.cvtColor(np.array([[[l_star, a_star, b_star]]], dtype=np.float32), cv2.COLOR_LAB2BGR)[0, 0]
    return tuple(int(round(float(np.clip(c, 0, 1)) * 255)) for c in bgr)


def make_face_image(skin_lab, hair_lab=(15, 2, 4), eye_lab=(30, 8, 14), size=400) -> tuple[bytes, dict]:
    """Rostro sintético: fondo gris azulado, óvalo de piel, ojos, cabello arriba. Devuelve la imagen y la 'detección'."""
    img = np.full((size, size, 3), lab_to_bgr(70, 0, -2), dtype=np.uint8)
    cx, cy = size // 2, int(size * 0.55)
    cv2.rectangle(img, (cx - 130, 0), (cx + 130, int(size * 0.20)), lab_to_bgr(*hair_lab), -1)  # cabello
    cv2.ellipse(img, (cx, cy), (110, 140), 0, 0, 360, lab_to_bgr(*skin_lab), -1)  # rostro
    eyes = [(cx - 45, int(size * 0.47)), (cx + 45, int(size * 0.47))]
    for ex, ey in eyes:
        cv2.circle(img, (ex, ey), 12, lab_to_bgr(*eye_lab), -1)
    _, encoded = cv2.imencode(".png", img)
    face = {
        "box": (cx - 110, cy - 140, 220, 280),
        "keypoints": [(float(eyes[0][0]), float(eyes[0][1])), (float(eyes[1][0]), float(eyes[1][1])),
                      (float(cx), float(cy)), (float(cx), float(cy + 60))],
        "score": 0.95,
    }
    return encoded.tobytes(), face


def post_photo(image_bytes: bytes):
    return client.post("/api/colorimetry/photo", files={"image": ("face.png", io.BytesIO(image_bytes), "image/png")})


# --- Foto ---------------------------------------------------------------------------------------------------------

@patch("app.services.colorimetry.analyzer._detect_face")
def test_photo_measures_a_warm_skin_with_dark_hair(mock_detect):
    image, face = make_face_image(skin_lab=(65, 13, 26), hair_lab=(14, 2, 4))
    mock_detect.return_value = face

    response = post_photo(image)

    assert response.status_code == 200
    features = response.json()["features"]
    assert features["skin"]["warmth"] > 0.5, features["skin"]
    # Pañuelos virtuales: una piel dorada armoniza más con beige, marrón y naranja.
    drape = features["skin"]["drape"]
    assert drape["preferred"] == "warm" and drape["score"] > 0.5, drape
    assert [d["name"] for d in drape["warm"]["drapes"]] == ["Beige", "Brown", "Orange"]
    assert [d["name"] for d in drape["cool"]["drapes"]] == ["White", "Black", "Fuchsia"]
    assert features["hair"]["reliable"] is True
    assert features["hair"]["lightness"] < 25
    assert features["eyes"] is not None


@patch("app.services.colorimetry.analyzer._detect_face")
def test_photo_measures_a_cool_skin(mock_detect):
    image, face = make_face_image(skin_lab=(68, 19, 12))
    mock_detect.return_value = face

    features = post_photo(image).json()["features"]

    assert features["skin"]["warmth"] < -0.5, features["skin"]
    assert features["skin"]["drape"]["preferred"] == "cool"


@patch("app.services.colorimetry.analyzer._detect_face")
def test_photo_does_not_count_a_wall_or_forehead_as_hair(mock_detect):
    # Cabello igual a la piel (frente / calvicie): no es fiable.
    image, face = make_face_image(skin_lab=(65, 13, 26), hair_lab=(65, 13, 26))
    mock_detect.return_value = face

    features = post_photo(image).json()["features"]

    assert features["hair"] is None or features["hair"]["reliable"] is False


@patch("app.services.colorimetry.analyzer._detect_face")
def test_photo_without_face_is_rejected(mock_detect):
    mock_detect.return_value = None
    image, _ = make_face_image(skin_lab=(65, 13, 26))

    response = post_photo(image)

    assert response.status_code == 422
    assert "No se detectó un rostro claro" in response.json()["detail"]


def test_photo_with_garbage_bytes_is_a_400():
    assert post_photo(b"not an image").status_code == 400


def test_face_detector_runs_with_real_model():
    # Sin mocks: valida que el modelo .tflite carga con la versión instalada de MediaPipe.
    from app.services.colorimetry.analyzer import _detect_face

    gray = np.full((200, 200, 3), 210, dtype=np.uint8)
    assert _detect_face(gray) is None


# --- Reglas -------------------------------------------------------------------------------------------------------

WARM_PHOTO = {"skin": {"hex": "#c99a6e", "lightness": 60.0, "hue": 62.0, "warmth": 0.9, "lab": [60, 13, 25]}}
COOL_PHOTO = {"skin": {"hex": "#e0b3b1", "lightness": 72.0, "hue": 42.0, "warmth": -0.9, "lab": [72, 19, 12]}}


def test_warm_and_deep_is_autumn():
    result = decide(WARM_PHOTO, {"veins": "green", "tan_color": "golden", "hair_color": "dark_brown", "sun_reaction": "tans_fast"})
    assert (result["undertone"], result["season"], result["neutral"]) == ("Cálido", "Otoño", False)
    assert result["best_color"] in result["palette"]


def test_warm_and_light_is_spring():
    result = decide(WARM_PHOTO, {"veins": "green", "scarves": "warm", "hair_color": "blonde", "sun_reaction": "burns", "freckles": "light_orange"})
    assert (result["undertone"], result["season"]) == ("Cálido", "Primavera")


def test_cool_and_light_is_summer():
    result = decide(COOL_PHOTO, {"veins": "blue", "scarves": "cool", "hair_color": "light_brown", "sun_reaction": "burns", "tan_color": "none"})
    assert (result["undertone"], result["season"]) == ("Frío", "Verano")


def test_cool_and_deep_is_winter():
    result = decide(COOL_PHOTO, {"veins": "blue", "scarves": "cool", "hair_color": "black", "tan_color": "matte", "sun_reaction": "tans_fast"})
    assert (result["undertone"], result["season"]) == ("Frío", "Invierno")


def test_mixed_signals_give_neutral_with_a_closest_season():
    mixed = {"skin": {"hex": "#d0a58a", "lightness": 66.0, "hue": 55.0, "warmth": 0.0, "lab": [66, 15, 21]}}
    result = decide(mixed, {"veins": "mixed", "scarves": "both", "hair_color": "light_brown"})

    assert result["undertone"] == "Neutro"
    assert result["neutral"] is True
    assert result["season"] in {"Primavera", "Verano", "Otoño", "Invierno"}
    assert result["season_name"] in result["description"]
    assert len(result["palette"]) == 10
    assert result["makeup"]["undertone"].startswith("Neutral")
    assert len(result["avoid"]) == 6  # neutro: los extremos (neones, saturadísimos)


def test_without_any_evidence_it_is_neutral_with_low_confidence():
    result = decide({}, {})
    assert result["neutral"] is True
    assert result["confidence_label"] == "low"


def test_result_is_complete_for_the_screen():
    result = decide(WARM_PHOTO, {"veins": "green"})
    for key in ("season", "season_name", "undertone", "undertone_name", "contrast", "description", "best_color",
                "palette", "makeup", "detected", "reasons", "confidence", "confidence_label"):
        assert key in result
    assert {"undertone", "foundation", "lips", "eyes"} <= set(result["makeup"])
    assert all(color["hex"].startswith("#") for color in result["palette"])
    assert result["detected"]["skin"] == "#c99a6e"
    assert any(reason["source"] == "veins" for reason in result["reasons"])


def test_makeup_foundation_follows_the_undertone():
    warm = decide(WARM_PHOTO, {"veins": "green", "scarves": "warm"})
    cool = decide(COOL_PHOTO, {"veins": "blue", "scarves": "cool"})
    assert "yellow" in warm["makeup"]["foundation"]
    assert "blu" in cool["makeup"]["foundation"]


def test_contrast_uses_the_darkest_feature():
    high = decide({"skin": {"lightness": 72.0, "warmth": 0.5, "hue": 58, "hex": "#d9b99a"}}, {"hair_color": "black"})
    low = decide({"skin": {"lightness": 60.0, "warmth": 0.5, "hue": 58, "hex": "#c49a77"}}, {"hair_color": "light_brown"})
    assert high["contrast"] == "Alto"
    assert low["contrast"] == "Suave / Bajo"


# --- Endpoints ----------------------------------------------------------------------------------------------------

def test_result_endpoint_combines_features_and_answers():
    response = client.post("/api/colorimetry/result", json={"features": WARM_PHOTO, "answers": {"veins": "green", "hair_color": "black"}})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["undertone"] == "Cálido"


def test_result_endpoint_rejects_unknown_answers():
    response = client.post("/api/colorimetry/result", json={"features": WARM_PHOTO, "answers": {"veins": "purple"}})
    assert response.status_code == 422


@patch("app.services.colorimetry.analyzer._detect_face")
def test_legacy_endpoint_still_returns_a_result(mock_detect):
    image, face = make_face_image(skin_lab=(65, 13, 26))
    mock_detect.return_value = face

    response = client.post(
        "/api/colorimetry?profile_id=user_abc123",
        files={"image": ("face.png", io.BytesIO(image), "image/png")},
        data={"answers": json.dumps({"veins": "green"})},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile_id"] == "user_abc123"
    assert data["status"] == "completed"
    for key in ("season", "undertone", "contrast", "metrics"):
        assert key in data["result"]


@patch("app.services.colorimetry.analyzer._detect_face")
def test_virtual_drape_decides_the_undertone_without_asking_the_user(mock_detect):
    # Foto de piel dorada + ninguna respuesta de pañuelos: el resultado sale cálido y cita la prueba virtual.
    image, face = make_face_image(skin_lab=(65, 13, 26))
    mock_detect.return_value = face
    features = post_photo(image).json()["features"]

    result = client.post("/api/colorimetry/result", json={"features": features, "answers": {}}).json()["result"]

    assert result["undertone"] == "Cálido"
    assert result["drape"]["preferred"] == "warm"
    assert any(reason["source"] == "virtual-drape" for reason in result["reasons"])


def test_every_season_lists_ten_recommended_and_ten_colors_to_avoid():
    for features, answers in ((WARM_PHOTO, {"veins": "green", "hair_color": "black"}), (WARM_PHOTO, {"veins": "green", "hair_color": "blonde"}),
                              (COOL_PHOTO, {"veins": "blue", "hair_color": "light_brown"}), (COOL_PHOTO, {"veins": "blue", "hair_color": "black"})):
        result = decide(features, answers)
        assert len(result["palette"]) == 10, result["season"]
        assert len(result["avoid"]) == 10, result["season"]
        assert len({color["name"] for color in result["palette"]}) == 10
        palette_hexes = {color["hex"].lower() for color in result["palette"]}
        assert not palette_hexes & {color["hex"].lower() for color in result["avoid"]}


@patch("app.services.colorimetry.analyzer._detect_face")
def test_photo_reports_what_it_could_not_read(mock_detect):
    # Cara chica: no se distingue el iris; cabello igual a la piel: no es fiable. La app lo confirma con la persona.
    image, face = make_face_image(skin_lab=(65, 13, 26), hair_lab=(65, 13, 26), size=200)
    face["box"] = (50, 40, 100, 130)  # < 110 px de ancho
    mock_detect.return_value = face

    features = post_photo(image).json()["features"]

    assert "eyes" in features["missing"]
    assert "hair" in features["missing"]


def test_confirmed_eyes_hair_and_skin_tone_are_used_and_shown():
    result = decide(WARM_PHOTO, {"eye_color": "hazel", "hair_color": "dark_brown", "skin_tone": "tan_olive"})

    assert result["detected"]["eyes"] == "#8a6a3a"
    assert result["detected"]["hair"] == "#3d2a20"
    assert set(result["detected"]["confirmed"]) == {"eyes", "hair"}
    sources = {reason["source"] for reason in result["reasons"]}
    assert {"eyes", "depth-eyes", "depth-skin-tone"} <= sources


def test_gray_eyes_lean_cool_and_brown_eyes_lean_warm():
    cool = decide({}, {"eye_color": "gray"})
    warm = decide({}, {"eye_color": "brown"})
    assert cool["scores"]["undertone"] < 0 < warm["scores"]["undertone"]


def test_result_endpoint_accepts_the_confirmation_answers():
    response = client.post("/api/colorimetry/result", json={"features": WARM_PHOTO, "answers": {"eye_color": "blue", "skin_tone": "fair"}})
    assert response.status_code == 200
    assert client.post("/api/colorimetry/result", json={"features": WARM_PHOTO, "answers": {"eye_color": "purple"}}).status_code == 422


# --- Caso real: foto de un hombre de piel cobriza, cabello negro y ojos café oscuro; contesta venas verdes, bronceado
# mate, se broncea poco, sin canas. Antes salía "Invierno, frío, confianza alta"; el análisis manual da Otoño profundo,
# neutro-cálido, con Invierno como alternativa.
CESAR_PHOTO = {
    "skin": {"hex": "#d8957c", "lab": [67.8, 22.09, 23.73], "lightness": 67.8, "hue": 47.05, "warmth": -0.106,
             "drape": {"score": -0.15, "preferred": "cool"}},
    "eyes": {"hex": "#694d43", "lightness": 35.35, "warmth": 0.516, "reliable": True},
    "hair": {"hex": "#222222", "lightness": 24.0, "warmth": -0.2, "reliable": True},
    "lighting": {"white_reference": True},
}
CESAR_ANSWERS = {"veins": "green", "tan_color": "matte", "sun_reaction": "tans_some", "freckles": "none",
                 "grey_hair": "none_yet", "hair_color": "black"}


def test_contradicting_signals_give_neutral_leaning_warm_not_a_confident_winter():
    result = decide(CESAR_PHOTO, CESAR_ANSWERS)

    assert result["neutral"] is True
    assert result["undertone_strength"] == "leaning"
    assert result["undertone_name"] == "Neutral-warm"
    assert result["season"] == "Otoño"
    assert result["variant"] == "deep_autumn" and result["variant_name"] == "Deep Autumn"
    assert "alternative_season_name" not in result
    assert result["confidence_label"] != "high"
    assert len(result["palette"]) == 10 and len(result["avoid"]) == 10  # paleta de Otoño, no la neutra
    assert "Neutral-warm" in result["description"]
    assert result["makeup"]["undertone"] == "Neutral-warm"


def test_dark_hair_and_dark_eyes_never_make_the_undertone_cool():
    # Mismas señales de temperatura, con y sin cabello negro y ojos oscuros: la temperatura no cambia.
    base = {"skin": CESAR_PHOTO["skin"]}
    with_dark = dict(base, eyes={"hex": "#1d1a1a", "lightness": 12.0, "warmth": 0.0, "reliable": True},
                     hair={"hex": "#111111", "lightness": 12.0, "warmth": 0.0, "reliable": True})
    plain = decide(base, {"veins": "green"})
    dark = decide(with_dark, {"veins": "green", "hair_color": "black"})
    assert dark["scores"]["undertone"] >= plain["scores"]["undertone"] - 0.001
    assert dark["depth"] == "deep"


def test_a_single_answer_cannot_decide_the_season():
    only_matte_tan = decide(CESAR_PHOTO, {"tan_color": "matte"})
    assert only_matte_tan["confidence_label"] != "high"
    # y una sola respuesta tampoco empuja un resultado claro por sí sola cuando la foto la contradice
    assert only_matte_tan["undertone_strength"] != "clear" or only_matte_tan["confidence"] < 0.65


def test_unknown_lighting_lowers_the_confidence():
    answers = {"veins": "blue", "tan_color": "matte", "scarves": "cool"}
    known = decide({"skin": COOL_PHOTO["skin"], "lighting": {"white_reference": True}}, answers)
    unknown = decide({"skin": COOL_PHOTO["skin"], "lighting": {"white_reference": False}}, answers)
    assert unknown["confidence"] < known["confidence"]


def test_contradicting_signals_lower_the_confidence():
    agree = decide(WARM_PHOTO, {"veins": "green", "tan_color": "golden"})
    clash = decide(WARM_PHOTO, {"veins": "green", "tan_color": "matte"})
    assert clash["confidence"] < agree["confidence"]


@patch("app.services.colorimetry.analyzer._detect_face")
def test_hair_is_measured_at_the_hairline_not_on_the_background_above_it(mock_detect):
    # Fondo claro arriba, cabello negro de flequillo hasta casi las cejas y la cara debajo.
    size = 400
    img = np.full((size, size, 3), lab_to_bgr(80, 0, -2), dtype=np.uint8)  # techo claro
    cv2.rectangle(img, (90, 60), (310, 150), lab_to_bgr(12, 0, -1), -1)  # cabello
    cx, cy = size // 2, int(size * 0.62)
    cv2.ellipse(img, (cx, cy), (110, 130), 0, 0, 360, lab_to_bgr(66, 20, 22), -1)
    cv2.rectangle(img, (90, 60), (310, 150), lab_to_bgr(12, 0, -1), -1)  # el flequillo tapa la frente
    eyes = [(cx - 45, 196), (cx + 45, 196)]
    for ex, ey in eyes:
        cv2.circle(img, (ex, ey), 10, lab_to_bgr(30, 8, 12), -1)
    _, encoded = cv2.imencode(".png", img)
    mock_detect.return_value = {
        "box": (cx - 110, 130, 220, 260),
        "keypoints": [(float(eyes[0][0]), 196.0), (float(eyes[1][0]), 196.0), (float(cx), 250.0), (float(cx), 300.0)],
        "score": 0.95,
    }

    features = post_photo(encoded.tobytes()).json()["features"]

    assert features["hair"] is not None and features["hair"]["reliable"] is True
    assert features["hair"]["lightness"] < 25, features["hair"]  # es el cabello, no el techo claro


def test_a_dark_brown_iris_is_not_counted_as_cool():
    from app.services.colorimetry.analyzer import _eye_features

    # Iris café muy oscuro casi sin color (como sale en muchas fotos): no suma ni a cálido ni a frío.
    lab = np.zeros((200, 200, 3), dtype=np.float32)
    lab[..., 0], lab[..., 1], lab[..., 2] = 14.0, 3.0, 4.0
    face = {"box": (40, 40, 120, 120), "keypoints": [(70.0, 90.0), (130.0, 90.0)], "score": 0.9}
    eyes = _eye_features(lab, face)
    assert eyes["warmth"] == 0.0

    gray = lab.copy()
    gray[..., 0], gray[..., 1], gray[..., 2] = 55.0, 0.5, 1.0  # gris claro: este sí es frío
    assert _eye_features(gray, face)["warmth"] < 0


def test_all_twelve_variants_have_ten_colors_and_avoid_colors_from_the_opposite_variant():
    from app.services.colorimetry.variants import VARIANTS

    assert len(VARIANTS) == 12
    for key, v in VARIANTS.items():
        assert len(v["palette"]) == 10 and len({n for n, _ in v["palette"]}) == 10, key
        assert VARIANTS[v["opposite"]]["opposite"] == key, key
        assert v["signature"] in {n for n, _ in v["palette"]}, key


def test_the_variant_follows_temperature_depth_and_intensity():
    from app.services.colorimetry.variants import VARIANTS, closest_variants

    for key, v in VARIANTS.items():
        assert closest_variants(v["temperature"], v["depth"], v["chroma"])[0][0] == key
    assert closest_variants(-0.5, -0.1, -1.0)[0][0] == "soft_summer"


def test_drape_label_and_explanation_use_the_same_tolerant_verdict():
    close = dict(WARM_PHOTO["skin"], drape={"score": -0.1, "preferred": "cool"})
    result = decide({"skin": close}, {})
    assert result["drape"]["verdict"] == "balanced" and result["drape"]["preferred"] == "balanced"
    drape_reason = next(r for r in result["reasons"] if r["source"] == "virtual-drape")
    assert "about the same" in drape_reason["text"]
    clear = decide({"skin": dict(WARM_PHOTO["skin"], drape={"score": -0.6, "preferred": "cool"})}, {})
    assert clear["drape"]["verdict"] == "cool"


def test_signature_color_is_picked_from_the_persons_profile_and_avoid_note_matches_the_variant():
    light = decide(WARM_PHOTO, {"hair_color": "blonde", "sun_reaction": "burns", "veins": "green"})
    deep = decide(WARM_PHOTO, {"hair_color": "black", "sun_reaction": "tans_fast", "veins": "green"})
    assert light["best_color"] in light["palette"] and deep["best_color"] in deep["palette"]
    assert light["best_color"] != deep["best_color"] or light["variant"] != deep["variant"]
    assert deep["avoid_note"] and "light" in decide(CESAR_PHOTO, CESAR_ANSWERS)["avoid_note"]
