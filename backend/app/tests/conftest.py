"""Fixtures compartidas para pruebas contra MySQL real.

Cada prueba corre dentro de una transacción que se deshace al final: no deja datos.
Si MySQL no está disponible (DATABASE_URL vacío o contenedor apagado), esas pruebas se omiten.
"""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import config
from app.database.session import get_engine, get_session
from app.main import app
from app.services import mailer
from app.services.job_manager import jobs
from app.services.login_limiter import limiter, reset_limiter


@pytest.fixture
def db():
    try:
        connection = get_engine().connect()
    except Exception:
        pytest.skip("MySQL is not available")
    transaction = connection.begin()
    # create_savepoint: los commit() de los endpoints solo cierran un SAVEPOINT; el rollback final borra todo.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    def override():
        # Igual que get_session(): un error deshace lo pendiente (aquí, hasta el último SAVEPOINT).
        try:
            yield session
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_session] = override
    yield session
    app.dependency_overrides.clear()
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db, private_dir):
    limiter.clear()  # cada prueba empieza sin intentos fallidos acumulados
    reset_limiter.clear()
    mailer.outbox.clear()
    return TestClient(app)


def set_setting(name: str, value):
    """`settings` es un dataclass congelado: se cambia con object.__setattr__ (y se devuelve el valor anterior)."""
    original = getattr(config.settings, name)
    object.__setattr__(config.settings, name, value)
    return original


@pytest.fixture
def private_dir(tmp_path):
    """Archivos privados en una carpeta temporal: las pruebas nunca tocan backend/private."""
    original = set_setting("private_storage_path", tmp_path / "private")
    yield tmp_path / "private"
    set_setting("private_storage_path", original)


class FakeRedis:
    """Lo mínimo de Redis que usa JobManager, en memoria."""

    def __init__(self) -> None:
        self.hashes: dict[str, dict[str, str]] = {}
        self.lists: dict[str, list[str]] = {}

    def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    def hgetall(self, key):
        return dict(self.hashes.get(key, {}))

    def hdel(self, key, *fields):
        for field in fields:
            self.hashes.get(key, {}).pop(field, None)

    def rpush(self, key, value):
        self.lists.setdefault(key, []).append(value)


@pytest.fixture
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(jobs, "redis", fake)
    original = set_setting("internal_worker_token", "secret")
    yield fake
    set_setting("internal_worker_token", original)


WORKER = {"X-Worker-Token": "secret"}


def image(width: int = 32, height: int = 24, extension: str = ".png") -> bytes:
    """Una imagen real (la API decodifica cada imagen, así que bytes falsos no sirven)."""
    pixels = np.full((height, width, 3), (40, 120, 200), np.uint8)
    return cv2.imencode(extension, pixels)[1].tobytes()


def register(client: TestClient, username: str = "ana", account_type: str = "personal") -> dict:
    """Registra una cuenta y deja la sesión en la cookie del cliente."""
    body = {"type": account_type, "email": f"{username}@example.com", "password": "correct horse battery",
            "accept_privacy_notice": True, "name": username.title()}
    if account_type == "personal":
        body |= {"username": username, "birth_date": "2000-05-01", "height_cm": "165"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()
