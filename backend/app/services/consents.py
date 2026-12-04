"""Consentimientos expresos para datos sensibles (LFPDPPP art. 8): rostro y cuerpo.

`general` se acepta al registrarse y solo se revoca cerrando la cuenta.
Las filas no se editan salvo `revoked_at`; aceptar de nuevo crea otra fila.
Revocar borra lo que se obtuvo con ese consentimiento:
- face_photo → el resultado de colorimetría guardado.
- body_photo_avatar → el avatar y sus archivos.
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.models import Account, Colorimetry, Consent
from app.services.auth import current_notice, utcnow
from app.services.errors import ApiError

SENSITIVE = ("face_photo", "body_photo_avatar")


def active(db: Session, account: Account, purpose: str) -> Consent | None:
    return db.scalar(select(Consent).where(
        Consent.account_id == account.id, Consent.purpose == purpose, Consent.revoked_at.is_(None)
    ).order_by(Consent.granted_at.desc()))


def require(db: Session, account: Account, purpose: str) -> None:
    if active(db, account, purpose) is None:
        raise ApiError(403, f"Give the '{purpose}' consent first (POST /api/consents)")


def list_active(db: Session, account: Account) -> list[Consent]:
    return list(db.scalars(select(Consent).where(
        Consent.account_id == account.id, Consent.revoked_at.is_(None)).order_by(Consent.granted_at)))


def grant(db: Session, account: Account, purpose: str) -> Consent:
    if account.person is None:
        raise ApiError(403, "Only personal accounts use photos of people")
    consent = active(db, account, purpose)
    if consent is None:
        consent = Consent(account_id=account.id, privacy_notice_id=current_notice(db).id, purpose=purpose, granted_at=utcnow())
        db.add(consent)
        db.flush()
    return consent


def revoke(db: Session, account: Account, purpose: str) -> dict[str, bool]:
    if purpose not in SENSITIVE:
        raise ApiError(422, "The general consent ends by closing the account")
    rows = db.scalars(select(Consent).where(
        Consent.account_id == account.id, Consent.purpose == purpose, Consent.revoked_at.is_(None))).all()
    if not rows:
        raise ApiError(404, "That consent is not active")
    for row in rows:
        row.revoked_at = utcnow()
    deleted = False
    if account.person is not None and purpose == "face_photo":
        deleted = db.execute(delete(Colorimetry).where(Colorimetry.person_id == account.person.id)).rowcount > 0
    if account.person is not None and purpose == "body_photo_avatar":
        from app.services import avatar  # aquí para evitar una importación circular

        deleted = avatar.delete_avatar(db, account.person)
    return {"data_deleted": deleted}
