"""Avatar 3D, consentimientos y colorimetría guardada de la persona con sesión. Ver docs/api.md."""

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from redis.exceptions import RedisError

from app.api import files
from app.api.auth import DbSession, current_account, current_person
from app.database.models import Account, Person, PrivacyNotice
from app.schemas.avatar import AvatarAdjust, AvatarOut, JobStarted
from app.schemas.colorimetry import ColorimetryAnswers
from app.services import avatar, colorimetry_store, consents
from app.services.errors import ApiError
from app.services.job_manager import jobs

router = APIRouter(prefix="/api", tags=["avatar y privacidad"])
CurrentAccount = Annotated[Account, Depends(current_account)]
Me = Annotated[Person, Depends(current_person)]
Purpose = Literal["face_photo", "body_photo_avatar"]


# --- Consentimientos --------------------------------------------------------------------------------


class ConsentOut(BaseModel):
    purpose: str
    notice_version: str
    granted_at: datetime


def _consent_out(db, consent) -> ConsentOut:
    return ConsentOut(purpose=consent.purpose, granted_at=consent.granted_at,
                      notice_version=db.get(PrivacyNotice, consent.privacy_notice_id).version)


class ConsentIn(BaseModel):
    purpose: Purpose


@router.get("/consents")
def list_consents(account: CurrentAccount, db: DbSession) -> list[ConsentOut]:
    """Consentimientos vigentes (incluye `general`, aceptado al registrarse)."""
    return [_consent_out(db, c) for c in consents.list_active(db, account)]


@router.post("/consents", status_code=status.HTTP_201_CREATED)
def grant_consent(data: ConsentIn, account: CurrentAccount, db: DbSession) -> ConsentOut:
    """Llamar solo cuando la persona marcó la casilla correspondiente (sin marcar por defecto)."""
    consent = consents.grant(db, account, data.purpose)
    db.commit()
    return _consent_out(db, consent)


@router.delete("/consents/{purpose}")
def revoke_consent(purpose: str, account: CurrentAccount, db: DbSession) -> dict[str, bool]:
    """Revoca y borra lo obtenido con él: face_photo → colorimetría guardada; body_photo_avatar → avatar."""
    effects = consents.revoke(db, account, purpose)
    db.commit()
    return effects


# --- Colorimetría guardada ----------------------------------------------------------------------------


class SaveColorimetry(BaseModel):
    features: dict[str, Any]
    answers: ColorimetryAnswers = ColorimetryAnswers()


@router.put("/colorimetry/me")
def save_colorimetry(data: SaveColorimetry, me: Me, account: CurrentAccount, db: DbSession) -> dict[str, Any]:
    """Igual que /api/colorimetry/result, pero guarda el resultado (requiere el consentimiento face_photo)."""
    del me
    result = colorimetry_store.save(db, account, data.features, data.answers.model_dump())
    db.commit()
    return {"status": "completed", "result": result}


@router.get("/colorimetry/me")
def get_colorimetry(me: Me, account: CurrentAccount, db: DbSession) -> dict[str, Any]:
    del me
    return {"status": "completed", "result": colorimetry_store.load(db, account)}


@router.delete("/colorimetry/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_colorimetry(me: Me, account: CurrentAccount, db: DbSession) -> None:
    del me
    colorimetry_store.remove(db, account)
    db.commit()


# --- Avatar ---------------------------------------------------------------------------------------------


@router.get("/avatar")
def get_avatar(me: Me, db: DbSession) -> AvatarOut:
    return avatar.to_out(avatar.get(db, me))


@router.post("/avatar", status_code=status.HTTP_202_ACCEPTED)
async def create_avatar(me: Me, account: CurrentAccount, db: DbSession, image: Annotated[UploadFile, File()]) -> JobStarted:
    """Foto de cuerpo completo → job del worker. Consultar el avance en GET /api/jobs/{job_id}."""
    del me
    job_input = avatar.prepare(db, account, await files.read_upload(image))
    db.commit()
    try:
        state = jobs.create("avatar", job_input)
    except RedisError as error:
        avatar.mark_failed(db, account.person)
        db.commit()
        raise ApiError(503, "The processing queue is not available. Try again later.") from error
    return JobStarted(job_id=state.job_id, status=state.status)


@router.patch("/avatar")
def adjust_avatar(data: AvatarAdjust, me: Me, db: DbSession) -> AvatarOut:
    """Ajustes manuales de pecho, cintura, cadera, brazos, piernas y busto."""
    result = avatar.adjust(db, me, data.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(result)
    return avatar.to_out(result)


@router.get("/avatar/model", response_class=FileResponse)
def get_avatar_model(me: Me, db: DbSession) -> FileResponse:
    """El GLB del avatar. Solo su dueño: es la forma de su cuerpo."""
    return files.send(avatar.get(db, me).model_path, missing="The avatar has no model yet")


@router.delete("/avatar", status_code=status.HTTP_204_NO_CONTENT)
def delete_avatar(me: Me, db: DbSession) -> None:
    if not avatar.delete_avatar(db, me):
        raise ApiError(404, "You have no avatar yet")
    db.commit()
