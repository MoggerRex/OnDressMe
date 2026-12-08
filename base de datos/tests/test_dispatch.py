"""Elección de worker, reintento y worker caído (lógica pura de api/dispatch.py)."""
import asyncio

import pytest

from api.dispatch import LOCAL, NoWorkerAvailable, Registry, WorkerUnavailable


def registry(*loads, local=False):
    """Workers w1, w2... vivos con (activos, máximo) dados."""
    reg = Registry()
    reg.sync_workers([{"id": i + 1, "host": f"100.64.0.{i + 1}", "port": 8000, "active": True} for i in range(len(loads))])
    for i, (active, maximum) in enumerate(loads):
        reg.update_health(f"w{i + 1}", online=True, active=active, max_jobs=maximum)
    if local:
        reg.set_local("http://127.0.0.1:8000")
    return reg


def test_elige_el_de_menor_carga():
    assert registry((2, 2), (0, 2), (1, 2)).choose().key == "w2"


def test_la_carga_es_relativa_a_lo_que_acepta():
    # w1: 1 de 4 (25 %) gana a w2: 1 de 1 (100 %)
    assert registry((1, 4), (1, 1)).choose().key == "w1"


def test_empate_reparte_por_turnos():
    reg = registry((0, 1), (0, 1))
    first = asyncio.run(reg.run(_ok))
    second = asyncio.run(reg.run(_ok))
    assert {first, second} == {"w1", "w2"}


def test_cuenta_los_trabajos_que_la_central_ya_mando():
    reg = registry((0, 1), (0, 1))
    reg.targets["w1"].inflight = 1  # la central le mandó uno que el worker aún no reporta
    assert reg.choose().key == "w2"


def test_ignora_caidos_y_pausados():
    reg = registry((0, 1), (0, 1))
    reg.update_health("w1", online=False, error="x")
    assert reg.choose().key == "w2"
    reg.sync_workers([{"id": 2, "host": "100.64.0.2", "port": 8000, "active": False}])  # pausado: sale del registro
    assert reg.choose() is None


def test_sin_workers_trabaja_la_central():
    assert registry(local=True).choose().key == LOCAL
    assert registry().choose() is None


def test_la_central_solo_entra_si_no_hay_workers_vivos():
    reg = registry((5, 1), local=True)  # worker saturado pero vivo: sigue siendo preferido
    assert reg.choose().key == "w1"


def test_prefiere_al_que_ya_tiene_el_cuerpo_si_esta_vivo():
    reg = registry((0, 1), (1, 1))
    assert reg.choose(prefer="w2").key == "w2"
    reg.update_health("w2", online=False)
    assert reg.choose(prefer="w2").key == "w1"


async def _ok(target):
    return target.key


def test_reintenta_en_otro_si_el_worker_falla_y_lo_marca_caido():
    reg = registry((0, 1), (0, 1))
    calls = []

    async def send(target):
        calls.append(target.key)
        if target.key == "w1":
            raise WorkerUnavailable("ConnectError")
        return target.key

    assert asyncio.run(reg.run(send)) == "w2"
    assert calls == ["w1", "w2"]
    assert reg.targets["w1"].online is False and reg.targets["w1"].error == "ConnectError"
    assert reg.targets["w1"].inflight == 0 and reg.targets["w2"].inflight == 0


def test_error_pasajero_reintenta_pero_no_marca_caido():
    reg = registry((0, 1), (0, 1))

    async def send(target):
        if target.key == "w1":
            raise WorkerUnavailable("HTTP 503", offline=False)
        return target.key

    assert asyncio.run(reg.run(send)) == "w2"
    assert reg.targets["w1"].online is True


def test_cae_a_la_central_cuando_todos_los_workers_fallan():
    reg = registry((0, 1), (0, 1), local=True)

    async def send(target):
        if target.kind == "worker":
            raise WorkerUnavailable("down")
        return target.key

    assert asyncio.run(reg.run(send, attempts=3)) == LOCAL


def test_sin_a_quien_mandar_falla_con_el_ultimo_error():
    reg = registry((0, 1))

    async def send(target):
        raise WorkerUnavailable("ReadTimeout", offline=False, response="resp")

    with pytest.raises(NoWorkerAvailable) as error:
        asyncio.run(reg.run(send))
    assert error.value.last.response == "resp"
    with pytest.raises(NoWorkerAvailable):
        asyncio.run(Registry().run(_ok))


def test_un_error_que_no_es_del_worker_no_se_reintenta():
    reg = registry((0, 1), (0, 1))

    async def send(target):
        raise ValueError("la petición está mal")

    with pytest.raises(ValueError):
        asyncio.run(reg.run(send))
    assert reg.targets["w1"].inflight == 0


def test_sync_conserva_estado_y_quita_borrados():
    reg = registry((0, 1), (0, 1))
    reg.sync_workers([{"id": 1, "host": "100.64.0.1", "port": 9000, "active": True}])
    assert set(reg.targets) == {"w1"} and reg.targets["w1"].online and reg.targets["w1"].url.endswith(":9000")


def test_mapa_de_maniquies_y_limite():
    reg = Registry()
    reg.remember_avatar("a" * 32, "w1", '{"x":1}')
    reg.set_avatar_state("a" * 32, b"npz")
    assert reg.avatar_key("a" * 32) == "w1" and reg.avatar_state("a" * 32) == (b"npz", '{"x":1}')
    for i in range(Registry.MAX_AVATARS + 2):
        reg.remember_avatar(f"{i:032d}", "w1")
    assert reg.avatar_key("a" * 32) is None  # el más viejo se olvida
