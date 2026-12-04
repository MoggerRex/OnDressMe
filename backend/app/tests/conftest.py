"""Fixtures compartidas para pruebas contra MySQL real.

Cada prueba corre dentro de una transacción que se deshace al final: no deja datos.
Si MySQL no está disponible (DATABASE_URL vacío o contenedor apagado), esas pruebas se omiten.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database.session import get_engine, get_session
from app.main import app
from app.services.login_limiter import limiter


@pytest.fixture
def db():
    try:
        connection = get_engine().connect()
    except Exception:
        pytest.skip("MySQL is not available")
    transaction = connection.begin()
    # create_savepoint: los commit() de los endpoints solo cierran un SAVEPOINT; el rollback final borra todo.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    app.dependency_overrides[get_session] = lambda: session
    yield session
    app.dependency_overrides.clear()
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    limiter.clear()  # cada prueba empieza sin intentos fallidos acumulados
    return TestClient(app)


def register(client: TestClient, username: str = "ana", account_type: str = "personal") -> dict:
    """Registra una cuenta y deja la sesión en la cookie del cliente."""
    body = {"type": account_type, "email": f"{username}@example.com", "password": "correct horse battery",
            "accept_privacy_notice": True, "name": username.title()}
    if account_type == "personal":
        body |= {"username": username, "birth_date": "2000-05-01", "height_cm": "165"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()
