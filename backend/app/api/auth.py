"""Registro, inicio y cierre de sesión. La sesión viaja en una cookie HttpOnly (JavaScript no puede leerla)."""

from typing import Annotated

from fastapi import APIRouter, Body, Cookie, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Account, Person
from app.database.session import get_session
from app.schemas.account import ResetConfirm, ResetRequest, TokenIn
from app.schemas.auth import AccountOut, LoginRequest, PersonOut, RegisterRequest, StoreOut
from app.services import account as account_service
from app.services import auth
from app.services.login_limiter import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE = "odm_session"
DbSession = Annotated[Session, Depends(get_session)]
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE)]
# Paginación de listas: ?limit=20&offset=40 da la tercera página de 20.
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def current_account(db: DbSession, token: SessionCookie = None) -> Account:
    """Dependencia para cualquier endpoint privado: `account: Annotated[Account, Depends(current_account)]`."""
    account = auth.account_for_token(db, token)
    if account is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return account


def optional_account(db: DbSession, token: SessionCookie = None) -> Account | None:
    """Para endpoints públicos que muestran algo extra con sesión (p. ej. si una tienda es tu favorita)."""
    return auth.account_for_token(db, token)


def current_person(account: Annotated[Account, Depends(current_account)]) -> Person:
    """Para funciones solo de cuentas personales (clóset, outfits, amigos): una tienda recibe 403."""
    if account.person is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only personal accounts can do this")
    return account.person


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings.session_days * 24 * 3600,
        httponly=True,  # inaccesible para JavaScript: un XSS no puede robarla
        samesite="lax",  # no se envía en peticiones POST desde otros sitios (CSRF)
        secure=settings.cookie_secure,  # solo por HTTPS; True detrás del túnel de Cloudflare
        path="/api",
    )


def out(account: Account) -> AccountOut:
    return AccountOut(
        uuid=account.uuid,
        type=account.type,
        email=account.email,
        phone=account.phone,
        email_verified=account.email_verified_at is not None,
        person=PersonOut(uuid=account.person.uuid, username=account.person.username, name=account.person.name)
        if account.person
        else None,
        store=StoreOut(uuid=account.store.uuid, name=account.store.name) if account.store else None,
    )


def _run(db: Session, action):
    try:
        return action()
    except auth.AuthError as error:
        db.rollback()
        raise HTTPException(error.status, error.message) from error


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: Annotated[RegisterRequest, Body()], response: Response, db: DbSession) -> AccountOut:
    account = _run(db, lambda: auth.register(db, data))
    token = auth.open_session(db, account)
    db.commit()
    _set_cookie(response, token)
    return out(account)


@router.post("/login")
def login(data: LoginRequest, response: Response, db: DbSession) -> AccountOut:
    # Se revisa ANTES de verificar la contraseña: ni siquiera se gasta el cálculo de Argon2.
    wait = limiter.retry_after(data.email)
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    try:
        account = auth.authenticate(db, data.email, data.password)
    except auth.AuthError as error:
        db.rollback()
        limiter.record_failure(data.email)
        raise HTTPException(error.status, error.message) from error
    limiter.reset(data.email)
    token = auth.open_session(db, account)
    db.commit()
    _set_cookie(response, token)
    return out(account)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, token: SessionCookie = None) -> None:
    auth.close_session(db, token)
    db.commit()
    response.delete_cookie(COOKIE, path="/api")


@router.get("/me")
def me(account: Annotated[Account, Depends(current_account)]) -> AccountOut:
    return out(account)


# --- Enlaces que llegan por correo (no necesitan sesión) ------------------------------------------


@router.post("/verify-email")
def verify_email(data: TokenIn, db: DbSession) -> dict[str, bool]:
    account_service.verify_email(db, data.token)
    db.commit()
    return {"email_verified": True}


@router.post("/confirm-email-change")
def confirm_email_change(data: TokenIn, db: DbSession) -> dict[str, str]:
    account = account_service.confirm_email_change(db, data.token)
    db.commit()
    return {"email": account.email}


@router.post("/password-reset", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(data: ResetRequest, db: DbSession) -> None:
    """Siempre 202, exista o no el correo."""
    account_service.request_password_reset(db, data.email)
    db.commit()


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(data: ResetConfirm, db: DbSession) -> None:
    """Cambia la contraseña y cierra todas las sesiones de la cuenta."""
    account = account_service.reset_password(db, data.token, data.new_password)
    db.commit()
    limiter.reset(account.email)
