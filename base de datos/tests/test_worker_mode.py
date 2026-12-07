"""El servidor 3D en modo worker: token, escucha acotada y carga (middleware real de worker_mode.py)."""
import asyncio

import httpx
import pytest

from tests.fake_worker import make_app, worker_mode


def client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://w")


def test_sin_token_o_con_token_malo_rechaza_todo():
    async def main():
        async with client(make_app("w")) as http:
            assert (await http.get("/worker/health")).status_code == 401
            assert (await http.post("/generate-3d", files={"image": ("a", b"x")})).status_code == 401
            assert (await http.get("/worker/health", headers={"X-Worker-Token": "mal"})).status_code == 401
            ok = await http.get("/worker/health", headers={"X-Worker-Token": "test-token"})
            assert ok.status_code == 200 and ok.json()["active"] == 0 and ok.json()["max"] == 1
    asyncio.run(main())


def test_health_reporta_los_trabajos_en_curso():
    async def main():
        app = make_app("w", delay=0.3)
        headers = {"X-Worker-Token": "test-token"}
        async with client(app) as http:
            job = asyncio.ensure_future(http.post("/generate-3d", files={"image": ("a", b"x")}, headers=headers))
            await asyncio.sleep(0.1)
            assert (await http.get("/worker/health", headers=headers)).json()["active"] == 1
            await job
            assert (await http.get("/worker/health", headers=headers)).json()["active"] == 0
    asyncio.run(main())


def test_has_avatar():
    async def main():
        app = make_app("w")
        app.state.avatars["a" * 32] = {}
        headers = {"X-Worker-Token": "test-token"}
        async with client(app) as http:
            assert (await http.get(f"/worker/has-avatar/{'a' * 32}", headers=headers)).json() == {"found": True}
            assert (await http.get(f"/worker/has-avatar/{'b' * 32}", headers=headers)).json() == {"found": False}
    asyncio.run(main())


def test_no_arranca_sin_token_ni_escuchando_en_todas_las_interfaces(monkeypatch):
    monkeypatch.setenv("ONDRESSME_MODE", "worker")
    monkeypatch.setenv("WORKER_TOKEN", "")
    with pytest.raises(RuntimeError, match="WORKER_TOKEN"):
        worker_mode.Settings()
    monkeypatch.setenv("WORKER_TOKEN", "x")
    monkeypatch.setenv("WORKER_BIND_IP", "0.0.0.0")
    with pytest.raises(RuntimeError, match="WORKER_BIND_IP"):
        worker_mode.Settings()
    monkeypatch.setenv("WORKER_BIND_IP", "100.64.0.9")
    assert worker_mode.Settings().bind_ip == "100.64.0.9"


def test_modo_local_no_pide_token(monkeypatch):
    monkeypatch.setenv("ONDRESSME_MODE", "local")
    monkeypatch.setenv("WORKER_TOKEN", "")

    async def main():
        async with client(make_app("w")) as http:
            assert (await http.get("/worker/health")).json()["mode"] == "local"
    asyncio.run(main())
