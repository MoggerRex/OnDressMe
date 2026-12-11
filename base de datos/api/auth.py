"""Cuentas: registro, inicio y cierre de sesión, y datos del perfil.

La sesión es una cookie httpOnly con un token aleatorio; la base guarda solo su SHA-256
(account_session.token_hash), así una copia de la base no sirve para entrar.
"""
import hashlib
import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from api.config import ADMIN_PASSWORD, ADMIN_USERNAME, COOKIE_SECURE, SESSION_DAYS
from api.db import DB

router = APIRouter(prefix="/auth", tags=["cuentas"])
COOKIE = "ondressme_session"
hasher = PasswordHasher()
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE = re.compile(r"^\+[1-9]\d{7,14}$")
USERNAME = re.compile(r"^[a-z0-9._]{3,30}$")
# Un hash válido para comparar aunque el correo no exista: tarda lo mismo y no revela qué correos hay.
_DUMMY_HASH = hasher.hash(secrets.token_hex(16))


class RegisterIn(BaseModel):
    role: Literal["personal", "store"]
    name: str
    email: str
    phone: str
    password: str
    username: str | None = None
    birth_date: date | None = None
    height_cm: float | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: str
    email: str
    phone: str
    username: str | None = None  # solo cuentas personales; sin enviarlo se queda igual


def _email(value: str) -> str:
    email = value.strip().lower()
    if not EMAIL.match(email) or len(email) > 254:
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return email


def _phone(value: str) -> str:
    phone = re.sub(r"[\s().-]", "", value.strip())
    if not PHONE.match(phone):
        raise HTTPException(status_code=422, detail="Enter a valid international phone number, including its country code.")
    return phone


def _name(value: str) -> str:
    name = value.strip()
    if not name or len(name) > 80:
        raise HTTPException(status_code=422, detail="Enter a name of up to 80 characters.")
    return name


def account_out(db: Connection, account_id: int) -> dict:
    row = db.execute(text("""
        SELECT BIN_TO_UUID(a.uuid) AS id, a.type AS role, a.email, a.phone,
               COALESCE(s.name, p.name, 'Administrator') AS name,
               -- La fila person de una tienda es interna (su maniquí y clóset): no tiene usuario ni datos propios.
               IF(s.id IS NULL, p.username, NULL) AS username,
               IF(s.id IS NULL, p.birth_date, NULL) AS birth_date,
               IF(s.id IS NULL, p.height_cm, NULL) AS height_cm
        FROM account a
        LEFT JOIN person p ON p.account_id = a.id
        LEFT JOIN store s ON s.account_id = a.id
        WHERE a.id = :id
    """), {"id": account_id}).mappings().one()
    return {
        "id": row["id"], "role": row["role"], "name": row["name"], "email": row["email"],
        "phone": row["phone"] or "", "username": row["username"],
        "birthDate": row["birth_date"].isoformat() if row["birth_date"] else None,
        "heightCm": float(row["height_cm"]) if row["height_cm"] is not None else None,
    }


def _start_session(db: Connection, response: Response, account_id: int) -> None:
    token = secrets.token_urlsafe(32)
    db.execute(text("""
        INSERT INTO account_session (account_id, token_hash, expires_at)
        VALUES (:account, :hash, :expires)
    """), {
        "account": account_id,
        "hash": hashlib.sha256(token.encode()).digest(),
        "expires": datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=SESSION_DAYS),
    })
    response.set_cookie(
        COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
        secure=COOKIE_SECURE, path="/",
    )


def current_account(db: DB, token: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> int:
    if token:
        account_id = db.execute(text("""
            SELECT se.account_id FROM account_session se
            JOIN account a ON a.id = se.account_id
            WHERE se.token_hash = :hash AND se.revoked_at IS NULL AND se.expires_at > UTC_TIMESTAMP(6)
              AND a.deleted_at IS NULL
        """), {"hash": hashlib.sha256(token.encode()).digest()}).scalar()
        if account_id:
            return account_id
    raise HTTPException(status_code=401, detail="Sign in to continue.")


CurrentAccount = Annotated[int, Depends(current_account)]


_PERSON_OF = "SELECT id, BIN_TO_UUID(uuid) AS uuid FROM person WHERE account_id = :a"


def current_person(db: DB, account_id: CurrentAccount) -> dict:
    """La dueña del maniquí y el clóset: una cuenta personal o una tienda. El administrador no tiene."""
    row = db.execute(text(_PERSON_OF), {"a": account_id}).mappings().first()
    if row is None:
        row = _store_person(db, account_id)
    if row is None:
        raise HTTPException(status_code=403, detail="This account has no mannequin or closet.")
    return dict(row)


def _store_person(db: Connection, account_id: int):
    """Maniquí, prendas y publicaciones cuelgan de la tabla person, así que una tienda recibe ahí una fila interna
    la primera vez que los usa. Usuario, fecha y estatura son de relleno: nunca se muestran y la tienda no aparece
    en la búsqueda de personas. Devuelve None si la cuenta no es de tienda."""
    name = db.execute(text("""
        SELECT s.name FROM store s JOIN account a ON a.id = s.account_id
        WHERE s.account_id = :a AND a.type = 'store'
    """), {"a": account_id}).scalar()
    if name is None:
        return None
    # IGNORE: dos peticiones a la vez no chocan; la segunda lee la fila que creó la primera (FOR UPDATE).
    db.execute(text("""
        INSERT IGNORE INTO person (account_id, username, name, birth_date, height_cm, uuid)
        VALUES (:a, :username, :name, '1900-01-01', 170, :uuid)
    """), {"a": account_id, "username": "store." + secrets.token_hex(10), "name": name, "uuid": uuid.uuid4().bytes})
    return db.execute(text(_PERSON_OF + " FOR UPDATE"), {"a": account_id}).mappings().first()


CurrentPerson = Annotated[dict, Depends(current_person)]


def current_admin(db: DB, account_id: CurrentAccount) -> int:
    """Solo la cuenta admin (la que administra los workers) pasa."""
    if db.execute(text("SELECT type FROM account WHERE id = :id"), {"id": account_id}).scalar() != "admin":
        raise HTTPException(status_code=403, detail="Only the administrator can do this.")
    return account_id


CurrentAdmin = Annotated[int, Depends(current_admin)]


def seed_admin(db: Connection) -> str:
    """Crea o actualiza la cuenta admin desde ADMIN_PASSWORD (.env). Solo se guarda el hash Argon2."""
    if not ADMIN_PASSWORD:
        return "ADMIN_PASSWORD vacío: no se crea la cuenta admin."
    row = db.execute(text("SELECT id, password_hash FROM account WHERE type = 'admin' AND deleted_at IS NULL "
                          "ORDER BY id LIMIT 1")).mappings().first()
    if row is None:
        db.execute(text("""
            INSERT INTO account (type, email, password_hash, uuid) VALUES ('admin', :email, :hash, :uuid)
        """), {"email": ADMIN_USERNAME, "hash": hasher.hash(ADMIN_PASSWORD), "uuid": uuid.uuid4().bytes})
        return "Cuenta admin creada."
    try:
        hasher.verify(row["password_hash"], ADMIN_PASSWORD)
        changed = hasher.check_needs_rehash(row["password_hash"])
    except (VerifyMismatchError, InvalidHashError):
        changed = True  # la contraseña del .env cambió: manda el .env
    if changed:
        db.execute(text("UPDATE account SET password_hash = :h, email = :e WHERE id = :id"),
                   {"h": hasher.hash(ADMIN_PASSWORD), "e": ADMIN_USERNAME, "id": row["id"]})
        # las sesiones abiertas con la contraseña anterior dejan de valer
        db.execute(text("UPDATE account_session SET revoked_at = UTC_TIMESTAMP(6) "
                        "WHERE account_id = :id AND revoked_at IS NULL"), {"id": row["id"]})
        return "Contraseña del admin actualizada."
    db.execute(text("UPDATE account SET email = :e WHERE id = :id AND email <> :e"),
               {"e": ADMIN_USERNAME, "id": row["id"]})
    return "Cuenta admin al día."


@router.post("/register", status_code=201)
def register(data: RegisterIn, response: Response, db: DB) -> dict:
    email, phone, name = _email(data.email), _phone(data.phone), _name(data.name)
    if len(data.password) < 8:
        raise HTTPException(status_code=422, detail="Use a password with at least 8 characters.")
    if data.role == "personal":
        username = (data.username or "").strip().lower()
        if not USERNAME.match(username):
            raise HTTPException(status_code=422, detail="Choose a username of 3 to 30 letters, numbers, dots or underscores.")
        if data.birth_date is None or not date(1900, 1, 1) <= data.birth_date <= date.today():
            raise HTTPException(status_code=422, detail="Enter a valid birth date.")
        if data.height_cm is None or not 100 <= data.height_cm <= 250:
            raise HTTPException(status_code=422, detail="Enter your height in centimetres (100 to 250).")
    try:
        account_id = db.execute(text("""
            INSERT INTO account (type, email, password_hash, phone, uuid)
            VALUES (:type, :email, :hash, :phone, :uuid)
        """), {"type": data.role, "email": email, "hash": hasher.hash(data.password), "phone": phone,
               "uuid": uuid.uuid4().bytes}).lastrowid
        if data.role == "personal":
            db.execute(text("""
                INSERT INTO person (account_id, username, name, birth_date, height_cm, uuid)
                VALUES (:account, :username, :name, :birth, :height, :uuid)
            """), {"account": account_id, "username": username, "name": name, "birth": data.birth_date,
                   "height": round(data.height_cm, 1), "uuid": uuid.uuid4().bytes})
        else:
            db.execute(text("INSERT INTO store (account_id, name, uuid) VALUES (:account, :name, :uuid)"),
                       {"account": account_id, "name": name, "uuid": uuid.uuid4().bytes})
    except IntegrityError as error:
        if "uq_person_username" in str(error.orig):
            raise HTTPException(status_code=409, detail="That username is already taken.") from error
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from error
    _start_session(db, response, account_id)
    return account_out(db, account_id)


@router.post("/login")
def login(data: LoginIn, response: Response, db: DB) -> dict:
    row = db.execute(text("SELECT id, password_hash FROM account WHERE email = :e AND deleted_at IS NULL"),
                     {"e": data.email.strip().lower()}).mappings().first()
    try:
        hasher.verify(row["password_hash"] if row else _DUMMY_HASH, data.password)
    except (VerifyMismatchError, InvalidHashError):
        row = None
    if row is None:
        raise HTTPException(status_code=401, detail="The email or password is incorrect.")
    if hasher.check_needs_rehash(row["password_hash"]):
        db.execute(text("UPDATE account SET password_hash = :h WHERE id = :id"),
                   {"h": hasher.hash(data.password), "id": row["id"]})
    _start_session(db, response, row["id"])
    return account_out(db, row["id"])


@router.post("/logout", status_code=204)
def logout(response: Response, db: DB, token: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> None:
    if token:
        db.execute(text("""
            UPDATE account_session SET revoked_at = UTC_TIMESTAMP(6)
            WHERE token_hash = :hash AND revoked_at IS NULL
        """), {"hash": hashlib.sha256(token.encode()).digest()})
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(db: DB, account_id: CurrentAccount) -> dict:
    return account_out(db, account_id)


@router.patch("/me")
def update_me(data: ProfileIn, db: DB, account_id: CurrentAccount) -> dict:
    if db.execute(text("SELECT type FROM account WHERE id = :id"), {"id": account_id}).scalar() == "admin":
        raise HTTPException(status_code=403, detail="The administrator account has no profile to edit.")
    email, phone, name = _email(data.email), _phone(data.phone), _name(data.name)
    try:
        db.execute(text("UPDATE account SET email = :e, phone = :p WHERE id = :id"),
                   {"e": email, "p": phone, "id": account_id})
    except IntegrityError as error:
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from error
    db.execute(text("UPDATE person SET name = :n WHERE account_id = :id"), {"n": name, "id": account_id})
    if data.username is not None:
        username = data.username.strip().lstrip("@").lower()
        if not USERNAME.match(username):
            raise HTTPException(status_code=422, detail="Choose a username of 3 to 30 letters, numbers, dots or underscores.")
        try:
            db.execute(text("UPDATE person SET username = :u WHERE account_id = :id"), {"u": username, "id": account_id})
        except IntegrityError as error:
            raise HTTPException(status_code=409, detail="That username is already taken.") from error
    db.execute(text("UPDATE store SET name = :n WHERE account_id = :id"), {"n": name, "id": account_id})
    return account_out(db, account_id)
