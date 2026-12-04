"""Cerrar una cuenta y borrar sus datos (derecho de cancelación, LFPDPPP).

El soft delete no basta (docs/diccionario-datos.md, notas legales). Al cerrar la cuenta:
- Se BORRAN el contenido y los archivos: prendas, outfits, avatar, colorimetría, publicaciones,
  favoritos, amistades, planes, sesiones y tokens.
- Se ANONIMIZAN las filas que no se pueden borrar: `consent` es evidencia legal y apunta a la
  cuenta, así que `account` y `person`/`store` se quedan, sin ningún dato personal.
- Los respaldos conservan los datos hasta que rotan (14 días, infra/README.md).

No hay periodo de bloqueo: el borrado es inmediato y no se puede deshacer.
"""

import secrets
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.database.models import (
    Account,
    AccountSession,
    AccountToken,
    Avatar,
    Colorimetry,
    Consent,
    FavoriteListing,
    FavoriteStore,
    Friendship,
    Garment,
    Listing,
    ListingPhoto,
    Outfit,
    Plan,
    PlanParticipant,
)
from app.services import private_files
from app.services.auth import hash_password, utcnow


def _clear_profile_images(profile) -> None:
    private_files.remove(profile.photo_path)
    private_files.remove(profile.banner_path)
    profile.photo_path = profile.banner_path = profile.banner_color_hex = None


def delete_account(db: Session, account: Account) -> None:
    now = utcnow()
    person, store = account.person, account.store

    # Publicaciones (de personas y de tiendas) con sus fotos.
    listing_ids = select(Listing.id).where(Listing.account_id == account.id)
    for photo in db.scalars(select(ListingPhoto).where(ListingPhoto.listing_id.in_(listing_ids))):
        private_files.remove(photo.photo_path)
    db.execute(delete(ListingPhoto).where(ListingPhoto.listing_id.in_(listing_ids)))
    db.execute(delete(FavoriteListing).where(FavoriteListing.listing_id.in_(listing_ids)))
    db.execute(delete(Listing).where(Listing.account_id == account.id))

    if person is not None:
        db.execute(delete(FavoriteListing).where(FavoriteListing.person_id == person.id))
        db.execute(delete(FavoriteStore).where(FavoriteStore.person_id == person.id))
        db.execute(delete(PlanParticipant).where(PlanParticipant.person_id == person.id))
        hosted = select(Plan.id).where(Plan.host_id == person.id)
        db.execute(delete(PlanParticipant).where(PlanParticipant.plan_id.in_(hosted)))
        db.execute(delete(Plan).where(Plan.host_id == person.id))
        db.execute(delete(Friendship).where(or_(Friendship.requester_id == person.id, Friendship.addressee_id == person.id)))

        # Outfits antes que prendas: outfit_garment apunta a ambas.
        for outfit in db.scalars(select(Outfit).where(Outfit.person_id == person.id)):
            private_files.remove(outfit.image_path)
        db.execute(delete(Outfit).where(Outfit.person_id == person.id))
        for garment_uuid in db.scalars(select(Garment.uuid).where(Garment.person_id == person.id)):
            private_files.remove_tree(f"garments/{garment_uuid}")
        db.execute(delete(Garment).where(Garment.person_id == person.id))

        private_files.remove_tree(f"avatars/{person.uuid}")
        db.execute(delete(Avatar).where(Avatar.person_id == person.id))
        db.execute(delete(Colorimetry).where(Colorimetry.person_id == person.id))

        _clear_profile_images(person)
        person.username = f"deleted_{person.id}"
        person.name = "Deleted user"
        person.birth_date = date(1900, 1, 1)
        person.height_cm = Decimal("100.0")

    if store is not None:
        db.execute(delete(FavoriteStore).where(FavoriteStore.store_id == store.id))
        _clear_profile_images(store)
        store.name = "Deleted store"
        store.description = None

    db.execute(delete(AccountSession).where(AccountSession.account_id == account.id))
    db.execute(delete(AccountToken).where(AccountToken.account_id == account.id))
    db.execute(update(Consent).where(Consent.account_id == account.id, Consent.revoked_at.is_(None)).values(revoked_at=now))

    account.email = f"deleted-{account.uuid}@deleted.invalid"
    account.phone = None
    account.email_verified_at = None
    account.password_hash = hash_password(secrets.token_urlsafe(32))  # nadie conoce esta contraseña
    account.deleted_at = now
    db.flush()
