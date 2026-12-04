"""Gestión de la cuenta con sesión iniciada y los enlaces de un solo uso que llegan por correo.

Los tokens de correo funcionan igual que los de sesión: el real solo viaja en el enlace y en la
base queda su SHA-256 (tabla account_token). Cada token sirve una vez y caduca.
"""

import secrets
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.database.models import Account, AccountSession, AccountToken
from app.services import mailer
from app.services.auth import AuthError, check_password, hash_password, token_hash, utcnow
from app.services.login_limiter import reset_limiter

TOKEN_HOURS = {"verify_email": 48, "change_email": 24, "reset_password": 1}


def _issue(db: Session, account: Account, kind: str, new_email: str | None = None) -> str:
    """Crea un token nuevo y anula los anteriores del mismo tipo: solo vale el último enlace."""
    db.execute(delete(AccountToken).where(
        AccountToken.account_id == account.id, AccountToken.type == kind, AccountToken.used_at.is_(None)
    ))
    token = secrets.token_urlsafe(32)
    db.add(AccountToken(
        account_id=account.id, type=kind, new_email=new_email, token_hash=token_hash(token),
        expires_at=utcnow() + timedelta(hours=TOKEN_HOURS[kind]),
    ))
    return token


def _redeem(db: Session, token: str, kind: str) -> tuple[AccountToken, Account]:
    row = db.scalar(
        select(AccountToken)
        .where(AccountToken.token_hash == token_hash(token), AccountToken.type == kind,
               AccountToken.used_at.is_(None), AccountToken.expires_at > utcnow())
        .with_for_update()  # dos clics al mismo tiempo: solo uno lo usa
    )
    account = db.get(Account, row.account_id) if row else None
    if row is None or account is None or account.deleted_at is not None:
        raise AuthError(400, "This link is invalid or has expired")
    row.used_at = utcnow()
    return row, account


def revoke_sessions(db: Session, account: Account, keep_token: str | None = None) -> int:
    """Cierra todas las sesiones de la cuenta salvo la actual (si se indica). Devuelve cuántas cerró."""
    query = update(AccountSession).where(AccountSession.account_id == account.id, AccountSession.revoked_at.is_(None))
    if keep_token:
        query = query.where(AccountSession.token_hash != token_hash(keep_token))
    return db.execute(query.values(revoked_at=utcnow())).rowcount


def _email_taken(db: Session, email: str, account: Account) -> bool:
    return db.scalar(select(Account.id).where(Account.email == email, Account.id != account.id)) is not None


# --- Con sesión ------------------------------------------------------------------------------------


def update_account(db: Session, account: Account, changes: dict) -> Account:
    if "phone" in changes:
        account.phone = changes["phone"]
    return account


def change_password(db: Session, account: Account, current: str, new: str, session_token: str | None) -> int:
    check_password(account, current)
    account.password_hash = hash_password(new)
    # Si alguien más tenía la contraseña, sus sesiones dejan de servir.
    return revoke_sessions(db, account, keep_token=session_token)


def send_verification(db: Session, account: Account) -> None:
    if account.email_verified_at is not None:
        raise AuthError(409, "Email already verified")
    token = _issue(db, account, "verify_email")
    mailer.send(account.email, "Confirma tu correo en OnDressMe",
                f"Para confirmar tu correo abre este enlace (vale 48 horas):\n{mailer.link('/verify-email', token)}")


def request_email_change(db: Session, account: Account, new_email: str, password: str) -> None:
    check_password(account, password)
    if new_email == account.email:
        raise AuthError(422, "That is already your email")
    if _email_taken(db, new_email, account):
        raise AuthError(409, "That email is already registered")
    token = _issue(db, account, "change_email", new_email=new_email)
    mailer.send(new_email, "Confirma tu nuevo correo en OnDressMe",
                f"Para usar este correo en tu cuenta abre este enlace (vale 24 horas):\n{mailer.link('/confirm-email', token)}")
    mailer.send(account.email, "Pidieron cambiar el correo de tu cuenta de OnDressMe",
                "Si no fuiste tú, cambia tu contraseña. El cambio no ocurre hasta que se confirme desde el nuevo correo.")


# --- Desde un enlace del correo (sin sesión) ------------------------------------------------------


def verify_email(db: Session, token: str) -> Account:
    _, account = _redeem(db, token, "verify_email")
    account.email_verified_at = account.email_verified_at or utcnow()
    return account


def confirm_email_change(db: Session, token: str) -> Account:
    row, account = _redeem(db, token, "change_email")
    if _email_taken(db, row.new_email, account):
        raise AuthError(409, "That email is already registered")
    account.email = row.new_email
    account.email_verified_at = utcnow()  # abrir el enlace prueba que el correo es suyo
    return account


def request_password_reset(db: Session, email: str) -> None:
    """Siempre responde igual, exista o no el correo: no revela qué cuentas existen."""
    if reset_limiter.retry_after(email):
        return
    reset_limiter.record_failure(email)
    account = db.scalar(select(Account).where(Account.email == email, Account.deleted_at.is_(None)))
    if account is None:
        return
    token = _issue(db, account, "reset_password")
    mailer.send(account.email, "Recupera tu contraseña de OnDressMe",
                f"Para elegir una contraseña nueva abre este enlace (vale 1 hora):\n{mailer.link('/reset-password', token)}\n\n"
                "Si no lo pediste, ignora este correo.")


def reset_password(db: Session, token: str, new_password: str) -> Account:
    _, account = _redeem(db, token, "reset_password")
    account.password_hash = hash_password(new_password)
    revoke_sessions(db, account)  # quien tuviera una sesión abierta la pierde
    return account
