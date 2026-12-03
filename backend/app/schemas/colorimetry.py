from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class ColorimetryAnswers(BaseModel):
    """Respuestas del formulario corto (todas opcionales: lo que no se responde simplemente no suma).

    Todas son de selección, así que no hay texto libre que pueda fallar.
    """

    model_config = ConfigDict(extra="forbid")

    veins: Literal["green", "blue", "mixed", "unsure"] | None = None
    tan_color: Literal["golden", "matte", "none", "unsure"] | None = None
    sun_reaction: Literal["tans_fast", "tans_some", "burns", "unsure"] | None = None
    freckles: Literal["none", "dark_brown", "light_orange"] | None = None
    grey_hair: Literal["early", "late", "none_yet"] | None = None
    hair_color: Literal["black", "dark_brown", "light_brown", "blonde", "red", "gray_white", "unsure"] | None = None
    scarves: Literal["cool", "warm", "both", "skip"] | None = None
    # Confirmaciones: solo se piden si la foto no alcanzó a leer ojos, cabello o piel.
    eye_color: Literal["black", "brown", "hazel", "green", "blue", "gray"] | None = None
    skin_tone: Literal["very_fair", "fair", "medium", "tan_olive", "deep"] | None = None


class ColorimetryResultRequest(BaseModel):
    """Medidas de la foto (lo que devolvió /api/colorimetry/photo) + respuestas del formulario."""

    features: dict[str, Any]
    answers: ColorimetryAnswers = ColorimetryAnswers()
