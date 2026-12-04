import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from app.schemas.colorimetry import ColorimetryAnswers, ColorimetryResultRequest
from app.services.colorimetry.analyzer import analyze_face_colorimetry, analyze_photo
from app.services.colorimetry.rules import decide

router = APIRouter(prefix="/api", tags=["colorimetry"])


def _wrap_errors(error: Exception) -> HTTPException:
    return HTTPException(
        status_code=400,
        detail=f"Error procesando la imagen para colorimetría: {str(error)}",
    )


@router.post("/colorimetry/photo")
async def colorimetry_photo(image: UploadFile = File(...)) -> dict:
    """Paso 1 del análisis: mide la foto (piel, ojos, cabello). El frontend la pide en cuanto se sube la foto, mientras
    la persona contesta el formulario, y después manda estas medidas junto con las respuestas a /colorimetry/result."""
    try:
        return {"status": "completed", "features": await analyze_photo(image)}
    except HTTPException:
        # 422 (sin rostro), 413 (muy pesada), 400 (imagen inválida), 503 (sin modelo) llegan tal cual.
        raise
    except Exception as error:
        raise _wrap_errors(error)


@router.post("/colorimetry/result")
def colorimetry_result(request: ColorimetryResultRequest) -> dict:
    """Paso 2: aplica las reglas de colorimetría a las medidas de la foto y las respuestas."""
    try:
        result = decide(request.features, request.answers.model_dump(exclude_none=True))
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=f"Medidas de la foto no válidas: {error}")
    return {"status": "completed", "result": result}


@router.post("/colorimetry")
async def analyze_colorimetry(
    profile_id: str,
    image: UploadFile = File(...),
    answers: str | None = Form(None),
) -> dict:
    """Todo en una llamada: foto + respuestas opcionales (JSON en el campo `answers`)."""
    parsed: dict | None = None
    if answers:
        try:
            parsed = ColorimetryAnswers.model_validate(json.loads(answers)).model_dump(exclude_none=True)
        except (json.JSONDecodeError, ValidationError) as error:
            raise HTTPException(status_code=422, detail=f"Respuestas no válidas: {error}")
    try:
        analysis_result = await analyze_face_colorimetry(image, parsed)
        return {
            "profile_id": profile_id,
            "status": "completed",
            "result": analysis_result,
        }
    except HTTPException:
        raise
    except Exception as error:
        raise _wrap_errors(error)


@router.get("/profile/{profile_id}")
def get_profile(profile_id: str) -> None:
    del profile_id
    raise HTTPException(
        status_code=501,
        detail="Profile persistence is reserved for a later implementation phase",
    )


@router.get("/wardrobe")
def get_wardrobe(profile_id: str) -> None:
    del profile_id
    raise HTTPException(
        status_code=501,
        detail="Wardrobe persistence is reserved for a later implementation phase",
    )
