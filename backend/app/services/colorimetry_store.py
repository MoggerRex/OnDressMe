"""Guardar el resultado de colorimetría de cada persona.

Solo se guarda el resultado (variante, subtono, puntuaciones, confianza): ni la foto, ni las respuestas,
ni los colores detectados de piel, cabello y ojos (el tono de piel puede revelar origen étnico).
La paleta, el maquillaje y la descripción se vuelven a construir con las mismas reglas al leerlo.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Account, ColorVariant, Colorimetry
from app.services import consents
from app.services.auth import utcnow
from app.services.colorimetry.rules import RULES_VERSION, appearance, clamp, decide
from app.services.errors import ApiError

CONTRAST_KEY = {"Alto": "high", "Medio": "medium", "Suave / Bajo": "soft"}
CONTRAST_LABEL = {value: key for key, value in CONTRAST_KEY.items()}


def _score(value: float) -> Decimal:
    return Decimal(str(round(clamp(float(value)), 3)))


def save(db: Session, account: Account, features: dict, answers: dict) -> dict:
    """Calcula el resultado (igual que /api/colorimetry/result) y lo guarda, reemplazando el anterior."""
    consents.require(db, account, "face_photo")
    result = decide(features, answers)
    person = account.person
    variant = db.scalar(select(ColorVariant).where(ColorVariant.code == result["variant"]))
    row = db.scalar(select(Colorimetry).where(Colorimetry.person_id == person.id)) or Colorimetry(person_id=person.id)
    strength = result["undertone_strength"]
    row.color_variant_id = variant.id
    row.undertone = "neutral" if strength != "clear" else result["lean"]
    row.undertone_lean = result["lean"]
    row.undertone_strength = strength
    row.depth = result["depth"]
    row.contrast = CONTRAST_KEY[result["contrast"]]
    row.undertone_score = _score(result["scores"]["undertone"])
    row.depth_score = _score(result["scores"]["depth"])
    row.chroma_score = _score(result["scores"]["chroma"])
    row.confidence = Decimal(str(result["confidence"]))
    row.confidence_label = result["confidence_label"]
    row.rules_version = RULES_VERSION
    row.analyzed_at = utcnow()
    db.add(row)
    db.flush()
    return result | {"analyzed_at": row.analyzed_at, "rules_version": RULES_VERSION}


def load(db: Session, account: Account) -> dict:
    row = db.scalar(select(Colorimetry).where(Colorimetry.person_id == account.person.id))
    if row is None:
        raise ApiError(404, "No saved color analysis")
    variant = db.get(ColorVariant, row.color_variant_id)
    scores = {"undertone": float(row.undertone_score), "depth": float(row.depth_score), "chroma": float(row.chroma_score)}
    look = appearance(variant.code, row.undertone_strength, row.undertone_lean,
                      scores["undertone"], scores["depth"], scores["chroma"])
    return look | {
        "neutral": row.undertone_strength != "clear",
        "balanced": row.undertone_strength == "balanced",
        "lean": row.undertone_lean,
        "contrast": CONTRAST_LABEL[row.contrast],
        "confidence": float(row.confidence),
        "confidence_label": row.confidence_label,
        "scores": scores,
        "analyzed_at": row.analyzed_at,
        "rules_version": row.rules_version,
    }


def remove(db: Session, account: Account) -> None:
    row = db.scalar(select(Colorimetry).where(Colorimetry.person_id == account.person.id))
    if row is None:
        raise ApiError(404, "No saved color analysis")
    db.delete(row)
