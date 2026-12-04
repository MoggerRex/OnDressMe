"""Perfil propio, y perfiles de otras personas y de tiendas. Ver docs/api.md."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse

from app.api import files
from app.api.auth import DbSession, Limit, Offset, current_account, current_person, optional_account
from app.database.models import Account, FavoriteStore, Person
from app.schemas.profile import PersonCard, PersonProfile, PersonPublic, ProfileUpdate, StoreProfile, StorePublic
from app.services import profile, social

router = APIRouter(prefix="/api", tags=["profile"])
CurrentAccount = Annotated[Account, Depends(current_account)]
CurrentPerson = Annotated[Person, Depends(current_person)]
ImageKind = Literal["photo", "banner"]


@router.get("/profile")
def get_profile(account: CurrentAccount) -> PersonProfile | StoreProfile:
    return profile.own_profile(account)


@router.patch("/profile")
def update_profile(data: ProfileUpdate, account: CurrentAccount, db: DbSession) -> PersonProfile | StoreProfile:
    profile.update_profile(db, account, data.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(account.person or account.store)
    return profile.own_profile(account)


@router.put("/profile/{kind}", status_code=status.HTTP_204_NO_CONTENT)
async def upload_image(kind: ImageKind, account: CurrentAccount, db: DbSession, image: Annotated[UploadFile, File()]) -> None:
    """Foto de perfil o banner (PNG, JPEG o WebP). Se guarda como WebP sin metadatos."""
    profile.set_image(db, account, kind, await files.read_upload(image))
    db.commit()


@router.delete("/profile/{kind}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(kind: ImageKind, account: CurrentAccount, db: DbSession) -> None:
    profile.remove_image(db, account, kind)
    db.commit()


# --- Personas (solo con sesión) --------------------------------------------------------------------


@router.get("/people")
def search_people(q: str, me: CurrentPerson, db: DbSession, limit: Limit = 20, offset: Offset = 0) -> list[PersonCard]:
    """Buscar por username o nombre, p. ej. para agregar amigos."""
    if len(q.strip()) < 2:
        return []
    return [profile.card(p) for p in profile.search_people(db, q.strip(), me.id, limit, offset)]


@router.get("/people/{username}")
def get_person(username: str, account: CurrentAccount, db: DbSession) -> PersonPublic:
    person = profile.find_person(db, username)
    relation = social.relation(db, account.person, person) if account.person else "none"
    return PersonPublic(
        username=person.username, name=person.name, relation=relation, banner_color_hex=person.banner_color_hex,
        photo_url=profile.person_image_url(person, "photo"), banner_url=profile.person_image_url(person, "banner"),
    )


@router.get("/people/{username}/{kind}", response_class=FileResponse)
def get_person_image(username: str, kind: ImageKind, account: CurrentAccount, db: DbSession) -> FileResponse:
    del account  # basta con tener sesión
    person = profile.find_person(db, username)
    return files.send(person.photo_path if kind == "photo" else person.banner_path)


# --- Tiendas (públicas) -----------------------------------------------------------------------------


def _store_public(db, store, account: Account | None) -> StorePublic:
    is_favorite = None
    if account is not None and account.person is not None:
        is_favorite = db.get(FavoriteStore, (account.person.id, store.id)) is not None
    return StorePublic(**profile.store_profile(store).model_dump(), is_favorite=is_favorite)


@router.get("/stores")
def list_stores(
    db: DbSession, account: Annotated[Account | None, Depends(optional_account)],
    q: str | None = None, limit: Limit = 50, offset: Offset = 0,
) -> list[StorePublic]:
    return [_store_public(db, s, account) for s in profile.list_stores(db, q, limit, offset)]


@router.get("/stores/{store_uuid}")
def get_store(store_uuid: UUID, db: DbSession, account: Annotated[Account | None, Depends(optional_account)]) -> StorePublic:
    return _store_public(db, profile.find_store(db, store_uuid), account)


@router.get("/stores/{store_uuid}/{kind}", response_class=FileResponse)
def get_store_image(store_uuid: UUID, kind: ImageKind, db: DbSession) -> FileResponse:
    store = profile.find_store(db, store_uuid)
    return files.send(store.photo_path if kind == "photo" else store.banner_path, cache=files.PUBLIC)
