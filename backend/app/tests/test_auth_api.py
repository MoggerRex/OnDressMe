"""Registro e inicio de sesión contra MySQL real (fixtures `db` y `client` en conftest.py)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from app.database.models import Account, AccountSession, Consent


def personal(**changes):
    body = {
        "type": "personal",
        "email": "Ana@Example.com ",
        "password": "correct horse battery",
        "accept_privacy_notice": True,
        "username": "Ana_C",
        "name": "Ana",
        "birth_date": "2000-05-01",
        "height_cm": "165.5",
        "phone": "+52 55 1234 5678",
    }
    body.update(changes)
    return body


def test_register_personal_opens_session(client, db):
    response = client.post("/api/auth/register", json=personal())
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ana@example.com"  # minúsculas y sin espacios
    assert body["phone"] == "+525512345678"
    assert body["person"]["username"] == "ana_c"
    assert body["store"] is None and body["email_verified"] is False
    assert "id" not in body and "password_hash" not in body

    cookie = response.headers["set-cookie"]
    assert "odm_session=" in cookie and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    assert client.get("/api/auth/me").json()["uuid"] == body["uuid"]

    account = db.scalar(select(Account).where(Account.email == "ana@example.com"))
    assert account.password_hash.startswith("$argon2id$")
    consent = db.scalar(select(Consent).where(Consent.account_id == account.id))
    assert consent.purpose == "general" and consent.revoked_at is None


def test_register_store(client):
    body = {"type": "store", "email": "shop@example.com", "password": "12345678", "accept_privacy_notice": True, "name": "Shop"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201
    assert response.json()["store"]["name"] == "Shop" and response.json()["person"] is None


def test_store_cannot_send_person_fields(client):
    body = {"type": "store", "email": "s@example.com", "password": "12345678", "accept_privacy_notice": True,
            "name": "Shop", "birth_date": "2000-01-01"}
    assert client.post("/api/auth/register", json=body).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"accept_privacy_notice": False},
        {"password": "short"},
        {"email": "not-an-email"},
        {"username": "a b"},
        {"height_cm": "30"},
        {"phone": "5512345678"},  # sin código de país
        {"birth_date": (date.today() - timedelta(days=17 * 365)).isoformat()},  # menor de edad
    ],
)
def test_register_rejects_invalid_data(client, changes):
    assert client.post("/api/auth/register", json=personal(**changes)).status_code == 422


def test_duplicate_email_and_username(client):
    assert client.post("/api/auth/register", json=personal()).status_code == 201
    same_email = client.post("/api/auth/register", json=personal(email="ANA@example.com", username="other"))
    same_username = client.post("/api/auth/register", json=personal(email="other@example.com"))
    assert same_email.status_code == 409 and "email" in same_email.json()["detail"]
    assert same_username.status_code == 409 and "username" in same_username.json()["detail"]


def test_login_logout(client):
    client.post("/api/auth/register", json=personal())
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401

    wrong_password = client.post("/api/auth/login", json={"email": "ana@example.com", "password": "nope"})
    unknown_email = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "nope"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()  # no revela qué correos existen

    assert client.post("/api/auth/login", json={"email": "ANA@example.com", "password": "correct horse battery"}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_expired_session_is_rejected(client, db):
    client.post("/api/auth/register", json=personal())
    db.execute(update(AccountSession).values(expires_at=date(2020, 1, 1)))
    assert client.get("/api/auth/me").status_code == 401


def test_login_limit_per_email(client):
    client.post("/api/auth/register", json=personal())
    wrong = {"email": "ana@example.com", "password": "nope"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=wrong).status_code == 401

    # Sexto intento: bloqueado aunque la contraseña sea la correcta.
    blocked = client.post("/api/auth/login", json=wrong | {"password": "correct horse battery"})
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
    # Otro correo no se ve afectado.
    assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "x"}).status_code == 401


def test_login_limiter_window_and_reset():
    from app.services.login_limiter import LoginLimiter

    now = [0.0]
    limiter = LoginLimiter(clock=lambda: now[0])
    for _ in range(5):
        limiter.record_failure("a@x.com")
    assert limiter.retry_after("a@x.com") == 15 * 60 + 1
    now[0] = 15 * 60 + 1  # pasa la ventana: los fallos viejos ya no cuentan
    assert limiter.retry_after("a@x.com") == 0
    limiter.record_failure("a@x.com")
    limiter.reset("a@x.com")  # un inicio de sesión correcto borra el conteo
    assert limiter.retry_after("a@x.com") == 0
