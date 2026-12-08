"""Qué IP acepta la ventana de admin: solo Tailscale o esta misma computadora."""
import pytest
from fastapi import HTTPException

pytest.importorskip("sqlalchemy")


def test_clean_host(monkeypatch):
    monkeypatch.setenv("MYSQL_APP_PASSWORD", "x")
    monkeypatch.setenv("ONDRESSME_MODE", "local")  # la config de la API (el conftest lo deja en worker para el fake)
    from api.workers import clean_host
    assert clean_host(" 100.121.138.3 ") == "100.121.138.3"
    assert clean_host("127.0.0.1") == "127.0.0.1"
    for bad in ("8.8.8.8", "192.168.1.5", "169.254.169.254", "100.128.0.1", "example.com", "100.1.2", "::1", ""):
        with pytest.raises(HTTPException):
            clean_host(bad)
