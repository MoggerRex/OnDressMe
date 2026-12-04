"""Reglas de cuentas y sesiones. Los endpoints (app/api/auth.py) solo llaman a estas funciones."""

import hashlib
import secrets
from datetime import UTC, date, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Account, AccountSession, Consent, Person, PrivacyNotice, Store
from app.schemas.auth import RegisterPersonal, RegisterRequest
from app.services.errors import ApiError

# Parámetros por defecto de argon2-cffi: Argon2id, recomendados por OWASP.
_hasher = PasswordHasher()
# Se verifica contra este hash cuando el correo no existe, para que la respuesta tarde lo mismo
# y nadie pueda adivinar qué correos están registrados midiendo el tiempo.
_DUMMY_HASH = _hasher.hash("not-a-real-password")
MIN_AGE = 18


class AuthError(ApiError):
    """Error de cuentas; mismo comportamiento que ApiError."""


def utcnow() -> datetime:
    # MySQL guarda DATETIME sin zona; por convención siempre es UTC.
    return datetime.now(UTC).replace(tzinfo=None)


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _age(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def current_notice(db: Session) -> PrivacyNotice:
    """El aviso de privacidad vigente: el más reciente que ya entró en vigor."""
    notice = db.scalar(
        select(PrivacyNotice).where(PrivacyNotice.effective_from <= utcnow()).order_by(PrivacyNotice.effective_from.desc())
    )
    if notice is None:
        raise AuthError(503, "No privacy notice is published yet")
    return notice


def register(db: Session, data: RegisterRequest) -> Account:
    """Crea account + person/store + consent en una sola transacción: o todo o nada."""
    if isinstance(data, RegisterPersonal) and _age(data.birth_date, utcnow().date()) < MIN_AGE:
        raise AuthError(422, f"You must be at least {MIN_AGE} years old")

    notice = current_notice(db)

    account = Account(type=data.type, email=data.email, password_hash=_hasher.hash(data.password), phone=data.phone)
    if isinstance(data, RegisterPersonal):
        account.person = Person(
            username=data.username, name=data.name, birth_date=data.birth_date, height_cm=data.height_cm
        )
    else:
        account.store = Store(name=data.name, description=data.description)
    db.add(account)
    try:
        db.flush()  # aquí MySQL revisa los UNIQUE de email y username
    except IntegrityError as error:
        db.rollback()
        field = "username" if "username" in str(error.orig) else "email"
        raise AuthError(409, f"That {field} is already registered") from error

    db.add(Consent(account_id=account.id, privacy_notice_id=notice.id, purpose="general", granted_at=utcnow()))
    return account


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def check_password(account: Account, password: str) -> None:
    """Para acciones delicadas con sesión iniciada (cambiar contraseña o correo, borrar la cuenta)."""
    try:
        _hasher.verify(account.password_hash, password)
    except VerificationError as error:
        raise AuthError(403, "Incorrect password") from error


def token_hash(token: str) -> bytes:
    return _token_hash(token)


def authenticate(db: Session, email: str, password: str) -> Account:
    account = db.scalar(select(Account).where(Account.email == email, Account.deleted_at.is_(None)))
    try:
        _hasher.verify(account.password_hash if account else _DUMMY_HASH, password)
    except VerificationError:
        account = None
    if account is None:
        # Mismo mensaje para correo inexistente y contraseña incorrecta.
        raise AuthError(401, "Invalid email or password")
    if _hasher.check_needs_rehash(account.password_hash):
        account.password_hash = _hasher.hash(password)  # si algún día subimos los parámetros
    return account


def open_session(db: Session, account: Account) -> str:
    """Devuelve el token para la cookie. En la base solo queda su SHA-256."""
    token = secrets.token_urlsafe(32)
    expires_at = utcnow() + timedelta(days=settings.session_days)
    db.add(AccountSession(account_id=account.id, token_hash=_token_hash(token), expires_at=expires_at))
    return token


def account_for_token(db: Session, token: str | None) -> Account | None:
    if not token:
        return None
    return db.scalar(
        select(Account)
        .join(AccountSession, AccountSession.account_id == Account.id)
        .where(
            AccountSession.token_hash == _token_hash(token),
            AccountSession.revoked_at.is_(None),
            AccountSession.expires_at > utcnow(),
            Account.deleted_at.is_(None),
        )
    )


def close_session(db: Session, token: str | None) -> None:
    if not token:
        return
    session = db.scalar(select(AccountSession).where(AccountSession.token_hash == _token_hash(token)))
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
