"""Cuenta: contraseña, sesiones, correo, recuperación y cierre de cuenta (MySQL real)."""

import re
from uuid import UUID

from sqlalchemy import func, select

from app.database.models import Account, AccountSession, Consent, Garment, Person
from app.services import mailer
from app.tests.conftest import image, register

PASSWORD = "correct horse battery"


def last_token() -> str:
    return re.search(r"token=([\w-]+)", mailer.outbox[-1].get_content()).group(1)


def login(client, email="ana@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_update_phone(client):
    register(client)
    assert client.patch("/api/account", json={"phone": "+52 55 1234 5678"}).json()["phone"] == "+525512345678"
    assert client.patch("/api/account", json={"phone": "123"}).status_code == 422


def test_change_password_closes_other_sessions(client):
    from fastapi.testclient import TestClient

    from app.main import app

    register(client)
    other = TestClient(app)
    assert login(other).status_code == 200
    body = {"current_password": "wrong password", "new_password": "a brand new password"}
    assert client.post("/api/account/password", json=body).status_code == 403
    body["current_password"] = PASSWORD
    assert client.post("/api/account/password", json=body).status_code == 204
    assert client.get("/api/auth/me").status_code == 200  # la sesión actual sigue
    assert other.get("/api/auth/me").status_code == 401  # la otra no
    assert login(client, password="a brand new password").status_code == 200


def test_revoke_other_sessions(client):
    from fastapi.testclient import TestClient

    from app.main import app

    register(client)
    other = TestClient(app)
    login(other)
    assert client.post("/api/account/sessions/revoke-others").json() == {"sessions_closed": 1}
    assert other.get("/api/auth/me").status_code == 401 and client.get("/api/auth/me").status_code == 200


def test_verify_email(client):
    register(client)
    assert client.post("/api/account/verify-email").status_code == 202
    token = last_token()
    assert client.post("/api/auth/verify-email", json={"token": "x" * 20}).status_code == 400
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert client.get("/api/auth/me").json()["email_verified"] is True
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 400  # un solo uso
    assert client.post("/api/account/verify-email").status_code == 409


def test_change_email(client):
    register(client, "bob")
    client.cookies.clear()
    register(client)
    assert client.post("/api/account/email", json={"new_email": "bob@example.com", "password": PASSWORD}).status_code == 409
    assert client.post("/api/account/email", json={"new_email": "new@example.com", "password": "nope"}).status_code == 403
    assert client.post("/api/account/email", json={"new_email": "New@Example.com", "password": PASSWORD}).status_code == 202
    assert mailer.outbox[-2]["To"] == "new@example.com"  # enlace al correo nuevo
    assert mailer.outbox[-1]["To"] == "ana@example.com"  # aviso al correo anterior
    token = re.search(r"token=([\w-]+)", mailer.outbox[-2].get_content()).group(1)
    assert client.post("/api/auth/confirm-email-change", json={"token": token}).json() == {"email": "new@example.com"}
    assert client.get("/api/auth/me").json()["email_verified"] is True


def test_password_reset(client):
    register(client)
    assert client.post("/api/auth/password-reset", json={"email": "nobody@example.com"}).status_code == 202
    assert len(mailer.outbox) == 0  # mismo 202, ningún correo
    assert client.post("/api/auth/password-reset", json={"email": "ana@example.com"}).status_code == 202
    token = last_token()
    assert client.post("/api/auth/password-reset/confirm", json={"token": token, "new_password": "short"}).status_code == 422
    assert client.post("/api/auth/password-reset/confirm", json={"token": token, "new_password": "a new long password"}).status_code == 204
    assert client.get("/api/auth/me").status_code == 401  # todas las sesiones se cerraron
    assert login(client).status_code == 401
    assert login(client, password="a new long password").status_code == 200


def test_password_reset_is_rate_limited(client):
    register(client)
    for _ in range(8):
        assert client.post("/api/auth/password-reset", json={"email": "ana@example.com"}).status_code == 202
    assert len(mailer.outbox) == 5  # LOGIN_MAX_FAILURES por ventana; después, silencio


def test_delete_account_anonymizes_and_removes_files(client, db, private_dir):
    account = register(client)
    client.put("/api/profile/photo", files={"image": ("me.png", image(), "image/png")})
    client.post("/api/garments", json={"name": "Tee", "garment_type": "tshirt"})
    assert any(private_dir.rglob("*.webp"))

    assert client.request("DELETE", "/api/account", json={"password": "nope"}).status_code == 403
    assert client.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert login(client).status_code == 401
    assert not any(private_dir.rglob("*.webp"))

    db.expire_all()
    row = db.scalar(select(Account).where(Account.uuid == UUID(account["uuid"])))
    assert row.deleted_at is not None and row.email.endswith("@deleted.invalid") and row.phone is None
    person = db.scalar(select(Person).where(Person.account_id == row.id))
    assert person.name == "Deleted user" and person.username.startswith("deleted_") and person.photo_path is None
    assert db.scalar(select(func.count()).select_from(Garment).where(Garment.person_id == person.id)) == 0
    assert db.scalar(select(func.count()).select_from(AccountSession).where(AccountSession.account_id == row.id)) == 0
    # El consentimiento se queda como evidencia, revocado.
    assert all(c.revoked_at for c in db.scalars(select(Consent).where(Consent.account_id == row.id)))
    # El correo y el username quedan libres.
    assert register(client)["person"]["username"] == "ana"
