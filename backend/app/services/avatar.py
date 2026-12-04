"""Avatar 3D: la foto de cuerpo va a un worker GPU y se BORRA al terminar, salga bien o mal.

Archivos en avatars/<uuid-persona>/: upload.webp (temporal), model.glb y base.npz (los sube el worker).
Requiere el consentimiento `body_photo_avatar`; revocarlo borra el avatar (services/consents.py).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Account, Avatar, Person
from app.schemas.avatar import AvatarOut
from app.schemas.jobs import JobInput
from app.services import consents, private_files
from app.services.errors import ApiError

FACTORS = ("chest_factor", "waist_factor", "hips_factor", "arms_factor", "legs_factor", "bust_cm")


def folder(person: Person) -> str:
    return f"avatars/{person.uuid}"


def to_out(avatar: Avatar) -> AvatarOut:
    url = f"/api/avatar/model?v={int(avatar.updated_at.timestamp())}" if avatar.model_path else None
    return AvatarOut(uuid=avatar.uuid, status=avatar.status, shape_source=avatar.shape_source, model_url=url,
                     updated_at=avatar.updated_at, **{f: getattr(avatar, f) for f in FACTORS})


def find(db: Session, person: Person) -> Avatar | None:
    return db.scalar(select(Avatar).where(Avatar.person_id == person.id))


def get(db: Session, person: Person) -> Avatar:
    avatar = find(db, person)
    if avatar is None:
        raise ApiError(404, "You have no avatar yet")
    return avatar


def prepare(db: Session, account: Account, photo: bytes) -> JobInput:
    """Guarda la foto (limpia, sin EXIF) y deja el avatar en `processing`. El endpoint encola el job tras el commit."""
    consents.require(db, account, "body_photo_avatar")
    person = account.person
    avatar = find(db, person)
    if avatar is not None and avatar.status == "processing":
        raise ApiError(409, "Your avatar is already being processed")
    upload = private_files.store_image(f"{folder(person)}/upload", photo, max_side=2048)
    if avatar is None:
        avatar = Avatar(person_id=person.id)
        db.add(avatar)
    avatar.status = "processing"
    db.flush()
    return JobInput(
        profile_id=str(person.uuid), asset_refs=[upload], storage="private", account=str(account.uuid),
        avatar=str(avatar.uuid), output_dir=folder(person), height_cm=float(person.height_cm),
        factors={f: float(getattr(avatar, f)) for f in FACTORS},
    )


def mark_failed(db: Session, person: Person) -> None:
    """Si no se pudo encolar: la foto se borra igual."""
    private_files.remove(f"{folder(person)}/upload.webp")
    avatar = find(db, person)
    if avatar is not None:
        avatar.status = "ready" if avatar.model_path else "failed"


def adjust(db: Session, person: Person, changes: dict) -> Avatar:
    avatar = get(db, person)
    for field, value in changes.items():
        if value is None:
            raise ApiError(422, f"{field} cannot be empty")
        setattr(avatar, field, value)
    db.flush()
    return avatar


def delete_avatar(db: Session, person: Person) -> bool:
    private_files.remove_tree(folder(person))
    avatar = find(db, person)
    if avatar is None:
        return False
    db.delete(avatar)
    db.flush()
    return True
