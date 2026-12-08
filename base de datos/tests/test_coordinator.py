"""El coordinador de punta a punta con workers simulados (procesos HTTP reales en puertos locales).

NO prueba la GPU ni Blender: los workers son tests/fake_worker.py (mismo contrato, trabajo falso).
"""
import asyncio
import json
import os
import socket
import threading
import time
from contextlib import contextmanager

import httpx
import uvicorn
from fastapi import FastAPI

from api.coordinator import Coordinator, Monitor, build_router
from api.dispatch import LOCAL, Registry
from tests.fake_worker import make_app

TOKEN = "test-token"
IMAGE = {"image": ("a.jpg", b"jpg", "image/jpeg")}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Fake:
    def __init__(self, name, delay=0.0, token=TOKEN):
        old = os.environ.get("WORKER_TOKEN")
        os.environ["WORKER_TOKEN"] = token
        self.app = make_app(name, delay)
        if old is not None:
            os.environ["WORKER_TOKEN"] = old
        self.port = free_port()
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        while not self.server.started:
            time.sleep(0.02)

    def row(self, id):
        return {"id": id, "host": "127.0.0.1", "port": self.port, "active": True, "token": TOKEN}

    def kill(self):
        self.server.should_exit = True
        self.thread.join(5)

    @property
    def jobs(self):
        return self.app.state.jobs


@contextmanager
def central(*fakes, local=None):
    """Una central con los workers dados (ya comprobados)."""
    registry = Registry()
    if local:
        registry.set_local(local)
    registry.sync_workers([f.row(i + 1) for i, f in enumerate(fakes)])
    app = FastAPI()
    app.include_router(build_router())
    box = {}

    async def setup():
        client = httpx.AsyncClient()
        coordinator = Coordinator(registry, client, job_timeout=10)
        app.state.coordinator = coordinator
        await coordinator.check_all()
        box["coordinator"] = coordinator
        box["http"] = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://central")
        return coordinator

    box["setup"] = setup
    box["registry"] = registry
    yield box


def run(box, scenario):
    async def main():
        coordinator = await box["setup"]()
        try:
            return await scenario(box["http"], coordinator, box["registry"])
        finally:
            await box["http"].aclose()
            await coordinator.client.aclose()
    return asyncio.run(main())


def test_reparte_trabajos_simultaneos_entre_workers():
    a, b = Fake("A", delay=0.4), Fake("B", delay=0.4)
    try:
        async def scenario(http, coordinator, registry):
            responses = await asyncio.gather(*(http.post("/coordinator/generate-3d", files=IMAGE) for _ in range(4)))
            assert all(r.status_code == 200 and r.content.startswith(b"glTF") for r in responses)
            return [r.headers["x-fake-worker"] for r in responses]
        with central(a, b) as box:
            served = run(box, scenario)
        assert sorted(served) == ["A", "A", "B", "B"]  # 2 y 2: la carga se balancea
    finally:
        a.kill(); b.kill()


def test_si_un_worker_desaparece_el_trabajo_se_reintenta_en_otro():
    a, b = Fake("A"), Fake("B")
    try:
        async def scenario(http, coordinator, registry):
            a.kill()  # la compu A se desconecta de Tailscale después de la última comprobación
            responses = [await http.post("/coordinator/generate-3d", files=IMAGE) for _ in range(2)]
            return responses, registry.targets["w1"].online
        with central(a, b) as box:
            responses, a_online = run(box, scenario)
        assert [r.status_code for r in responses] == [200, 200]
        assert {r.headers["x-fake-worker"] for r in responses} == {"B"}
        assert a_online is False
    finally:
        b.kill()


def test_la_ropa_de_un_cuerpo_cae_en_otro_worker_con_el_mismo_avatar_id():
    a, b = Fake("A"), Fake("B", delay=0.0)
    photos = {"front": ("f.jpg", b"1", "image/jpeg"), "back": ("b.jpg", b"2", "image/jpeg")}
    try:
        async def scenario(http, coordinator, registry):
            registry.targets["w2"].online = False  # B ocupado/caído: el cuerpo se crea en A
            created = await http.post("/coordinator/generate-3d", files=IMAGE)
            avatar_id = created.headers["x-avatar-id"]
            assert created.headers["x-fake-worker"] == "A"
            await asyncio.sleep(0.2)  # la central guarda el estado del cuerpo en segundo plano
            assert registry.avatar_state(avatar_id) is not None
            a.kill()
            registry.update_health("w2", online=True)
            garment = await http.post(f"/coordinator/wardrobe/{avatar_id}/create-from-photos", files=photos,
                                      data={"garment_type": "tshirt"})
            adjusted = await http.post("/coordinator/adjust-avatar", data={"avatar_id": avatar_id, "shape": "{}"})
            return garment, adjusted, avatar_id, registry
        with central(a, b) as box:
            garment, adjusted, avatar_id, registry = run(box, scenario)
        assert garment.status_code == 200 and json.loads(garment.content)["worker"] == "B"
        assert adjusted.status_code == 200 and adjusted.headers["x-fake-worker"] == "B"
        assert registry.avatar_key(avatar_id) == "w2"
        assert b.jobs.count("restore-avatar") == 1  # se reconstruyó una sola vez
    finally:
        b.kill()


def test_cuerpo_desconocido_responde_404_para_que_la_pagina_lo_restaure():
    a = Fake("A")
    try:
        async def scenario(http, coordinator, registry):
            return await http.post("/coordinator/adjust-avatar", data={"avatar_id": "0" * 32, "shape": "{}"})
        with central(a) as box:
            response = run(box, scenario)
        assert response.status_code == 404
    finally:
        a.kill()


def test_tras_reiniciar_la_central_localiza_el_cuerpo_preguntando_a_los_workers():
    a, b = Fake("A"), Fake("B")
    photos = {"front": ("f.jpg", b"1", "image/jpeg"), "back": ("b.jpg", b"2", "image/jpeg")}
    try:
        a.app.state.avatars["c" * 32] = {"shape": "{}"}  # un cuerpo que A ya tenía
        async def scenario(http, coordinator, registry):
            assert registry.avatar_key("c" * 32) is None
            garment = await http.post(f"/coordinator/wardrobe/{'c' * 32}/create-from-photos", files=photos,
                                      data={"garment_type": "tshirt"})
            return garment
        with central(a, b) as box:
            garment = run(box, scenario)
        assert json.loads(garment.content)["worker"] == "A"
    finally:
        a.kill(); b.kill()


def test_sin_workers_trabaja_el_servidor_local_de_la_central():
    local = Fake("LOCAL")
    try:
        async def scenario(http, coordinator, registry):
            return await http.post("/coordinator/generate-3d", files=IMAGE)
        # el servidor local no usa token: se le manda sin él (el fake en modo worker exigiría uno, así que se lo damos)
        with central(local=f"http://127.0.0.1:{local.port}") as box:
            box["registry"].targets[LOCAL].token = TOKEN
            response = run(box, scenario)
        assert response.status_code == 200 and response.headers["x-fake-worker"] == "LOCAL"
    finally:
        local.kill()


def test_sin_workers_ni_servidor_local_responde_503_claro():
    async def scenario(http, coordinator, registry):
        return await http.post("/coordinator/generate-3d", files=IMAGE)
    with central() as box:
        response = run(box, scenario)
    assert response.status_code == 503 and "No worker" in response.json()["detail"]


def test_token_incorrecto_deja_al_worker_caido_con_el_motivo():
    a = Fake("A", token="otro-token")
    try:
        async def scenario(http, coordinator, registry):
            return registry.targets["w1"].online, registry.targets["w1"].error
        with central(a) as box:
            online, error = run(box, scenario)
        assert online is False and "token" in error
    finally:
        a.kill()


def test_error_503_del_worker_se_reintenta_en_otro_sin_marcarlo_caido():
    a, b = Fake("A"), Fake("B")
    a.app.state.fail = 503
    try:
        async def scenario(http, coordinator, registry):
            registry.targets["w2"].reported_active = 1  # que A parezca más libre y lo elija primero
            response = await http.post("/coordinator/generate-3d", files=IMAGE)
            return response, registry.targets["w1"].online
        with central(a, b) as box:
            response, a_online = run(box, scenario)
        assert response.status_code == 200 and response.headers["x-fake-worker"] == "B"
        assert a.jobs == ["generate-3d"] and a_online is True
    finally:
        a.kill(); b.kill()


def test_si_todos_contestan_error_pasajero_se_devuelve_ese_error():
    a = Fake("A")
    a.app.state.fail = 503
    try:
        async def scenario(http, coordinator, registry):
            return await http.post("/coordinator/generate-3d", files=IMAGE)
        with central(a) as box:
            response = run(box, scenario)
        assert response.status_code == 503 and "simulated failure" in response.text
    finally:
        a.kill()


def test_lo_interno_del_worker_no_sale_por_el_coordinador():
    a = Fake("A")
    try:
        async def scenario(http, coordinator, registry):
            return (await http.get("/coordinator/worker/health")).status_code
        with central(a) as box:
            assert run(box, scenario) == 404
    finally:
        a.kill()


def test_el_monitor_detecta_cuantos_estan_vivos_y_anota_la_carga():
    a, b = Fake("A", delay=0.3), Fake("B")
    saved = {}
    try:
        async def scenario(http, coordinator, registry):
            monitor = Monitor(coordinator, lambda: [a.row(1), b.row(2)], lambda id, info: saved.__setitem__(id, info), 60)
            busy = asyncio.ensure_future(http.post("/coordinator/generate-3d", files=IMAGE))
            await asyncio.sleep(0.1)
            await monitor.refresh()
            during = dict(saved)
            await busy
            b.kill()
            await monitor.refresh()
            return during, dict(saved)
        with central(a, b) as box:
            during, after = run(box, scenario)
        assert during[1]["online"] and during[1]["active"] == 1 and during[1]["max"] == 1 and during[2]["active"] == 0
        assert after[1]["online"] is True and after[2]["online"] is False
    finally:
        a.kill()
