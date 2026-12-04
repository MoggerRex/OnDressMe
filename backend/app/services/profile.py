"""Perfil de personas y tiendas: datos, foto y banner.

Las imágenes se guardan en la carpeta privada (profiles/<uuid-cuenta>/) y se sirven por la API:
las de personas solo a usuarios con sesión; las de tiendas a cualquiera, porque el marketplace es público.
Las URLs llevan `?v=` con la fecha de cambio para que el navegador no muestre una foto vieja.
"""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import Account, Person, Store
from app.schemas.profile import PersonCard, PersonProfile, StoreProfile
from app.services import private_files
from app.services.auth import MIN_AGE, _age, utcnow
from app.services.errors import ApiError

IMAGE_SIDES = {"photo": 1024, "banner": 2048}


def _version(profile) -> int:
    return int(profile.updated_at.timestamp()) if profile.updated_at else 0


def person_image_url(person: Person, kind: str) -> str | None:
    path = person.photo_path if kind == "photo" else person.banner_path
    return f"/api/people/{person.username}/{kind}?v={_version(person)}" if path else None


def store_image_url(store: Store, kind: str) -> str | None:
    path = store.photo_path if kind == "photo" else store.banner_path
    return f"/api/stores/{store.uuid}/{kind}?v={_version(store)}" if path else None


def card(person: Person) -> PersonCard:
    return PersonCard(username=person.username, name=person.name, photo_url=person_image_url(person, "photo"))


def person_profile(person: Person) -> PersonProfile:
    return PersonProfile(
        uuid=person.uuid, username=person.username, name=person.name, birth_date=person.birth_date,
        height_cm=person.height_cm, banner_color_hex=person.banner_color_hex,
        photo_url=person_image_url(person, "photo"), banner_url=person_image_url(person, "banner"),
    )


def store_profile(store: Store) -> StoreProfile:
    return StoreProfile(
        uuid=store.uuid, name=store.name, description=store.description, banner_color_hex=store.banner_color_hex,
        photo_url=store_image_url(store, "photo"), banner_url=store_image_url(store, "banner"),
    )


def own_profile(account: Account) -> PersonProfile | StoreProfile:
    return person_profile(account.person) if account.person else store_profile(account.store)


def update_profile(db: Session, account: Account, changes: dict) -> None:
    profile = account.person or account.store
    only_person = {"username", "birth_date", "height_cm"} & changes.keys()
    if account.store and only_person:
        raise ApiError(422, f"Stores do not have: {', '.join(sorted(only_person))}")
    if account.person and "description" in changes:
        raise ApiError(422, "People do not have a description")
    for field in ("name", "username", "birth_date", "height_cm"):
        if field in changes and changes[field] is None:
            raise ApiError(422, f"{field} cannot be empty")
    if changes.get("birth_date") and _age(changes["birth_date"], utcnow().date()) < MIN_AGE:
        raise ApiError(422, f"You must be at least {MIN_AGE} years old")
    for field, value in changes.items():
        setattr(profile, field, value)
    if changes.get("banner_color_hex"):
        private_files.remove(profile.banner_path)
        profile.banner_path = None
    try:
        db.flush()
    except IntegrityError as error:
        raise ApiError(409, "That username is already taken") from error


def set_image(db: Session, account: Account, kind: str, data: bytes) -> None:
    profile = account.person or account.store
    path = private_files.store_image(f"profiles/{account.uuid}/{kind}", data, IMAGE_SIDES[kind])
    setattr(profile, f"{kind}_path", path)
    if kind == "banner":
        profile.banner_color_hex = None
    profile.updated_at = utcnow()  # cambia el ?v= de la URL aunque la ruta sea la misma


def remove_image(db: Session, account: Account, kind: str) -> None:
    profile = account.person or account.store
    private_files.remove(getattr(profile, f"{kind}_path"))
    setattr(profile, f"{kind}_path", None)


# --- Búsquedas públicas ----------------------------------------------------------------------------


def find_person(db: Session, username: str) -> Person:
    person = db.scalar(
        select(Person).join(Account).where(Person.username == username.lower(), Account.deleted_at.is_(None))
    )
    if person is None:
        raise ApiError(404, "Person not found")
    return person


def search_people(db: Session, query: str, exclude_id: int, limit: int, offset: int) -> list[Person]:
    """Por inicio del username o por parte del nombre (sin importar acentos ni mayúsculas: collation de MySQL)."""
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return list(db.scalars(
        select(Person).join(Account)
        .where(Account.deleted_at.is_(None), Person.id != exclude_id,
               or_(Person.username.like(f"{escaped.lower()}%"), Person.name.like(f"%{escaped}%")))
        .order_by(func.char_length(Person.username), Person.username)
        .limit(limit).offset(offset)
    ))


def find_store(db: Session, store_uuid) -> Store:
    store = db.scalar(select(Store).join(Account).where(Store.uuid == store_uuid, Account.deleted_at.is_(None)))
    if store is None:
        raise ApiError(404, "Store not found")
    return store


def list_stores(db: Session, query: str | None, limit: int, offset: int) -> list[Store]:
    statement = select(Store).join(Account).where(Account.deleted_at.is_(None))
    if query:
        statement = statement.where(Store.name.like(f"%{query.replace('%', '').replace('_', '')}%"))
    return list(db.scalars(statement.order_by(Store.name).limit(limit).offset(offset)))
