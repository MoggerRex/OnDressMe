"""Closet compartido (jam): reglas de la sala (JamStore) y su API HTTP, sin base de datos."""
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# api.config lee el entorno al importarse: sin .env de prueba, valores neutros (no se conecta a ninguna base).
os.environ.setdefault("MYSQL_APP_PASSWORD", "no-se-usa")
_mode = os.environ.get("ONDRESSME_MODE")  # el conftest lo deja en "worker", que api.config no acepta
os.environ["ONDRESSME_MODE"] = "local"
from api import jam  # noqa: E402
from api.auth import current_person  # noqa: E402
from api.db import _connection  # noqa: E402
from api.jam import JamError, JamStore, Member  # noqa: E402
os.environ["ONDRESSME_MODE"] = _mode or "local"

A, B, C, D, E = (f"00000000-0000-0000-0000-00000000000{n}" for n in range(1, 6))


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def member(person_id, name=None):
    return Member(id=person_id, name=name or f"N{person_id[-1]}", username=f"u{person_id[-1]}")


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(clock):
    return JamStore(clock=clock)


def test_la_jam_se_crea_al_entrar_el_primero(store):
    assert store.state(A)["jam"] is None
    jam_id = store.enter(member(A))
    state = store.state(A)["jam"]
    assert state["id"] == jam_id
    assert [m["id"] for m in state["members"]] == [A] and state["members"][0]["you"] is True


def test_entrar_dos_veces_devuelve_la_misma_jam(store):
    assert store.enter(member(A)) == store.enter(member(A))
    assert len(store.jams) == 1


def test_se_elimina_cuando_sale_el_ultimo(store):
    jam_id = store.enter(member(A))
    store.invite(A, B)
    store.accept(jam_id, member(B))
    store.leave(A)
    assert jam_id in store.jams  # B sigue adentro
    store.leave(B)
    assert store.jams == {} and store.state(B)["jam"] is None


def test_solo_entra_con_invitacion(store):
    jam_id = store.enter(member(A))
    with pytest.raises(JamError) as error:
        store.accept(jam_id, member(B))
    assert error.value.status == 404
    store.invite(A, B)
    assert store.state(B)["invites"][0]["jamId"] == jam_id
    store.accept(jam_id, member(B))
    assert store.state(B)["invites"] == [] and len(store.state(A)["jam"]["members"]) == 2


def test_maximo_cuatro_personas(store):
    jam_id = store.enter(member(A))
    for person in (B, C, D):
        store.invite(A, person)
        store.accept(jam_id, member(person))
    with pytest.raises(JamError) as error:
        store.invite(A, E)
    assert error.value.status == 409
    # Invitada cuando había lugar, pero se llena antes de que acepte.
    store.leave(D)
    store.invite(A, E)
    store.invite(A, D)
    store.accept(jam_id, member(E))
    with pytest.raises(JamError) as error:
        store.accept(jam_id, member(D))
    assert error.value.status == 409 and len(store.jams[jam_id].members) == 4


def test_no_se_puede_invitar_sin_jam_ni_a_alguien_que_ya_esta(store):
    with pytest.raises(JamError):
        store.invite(A, B)
    jam_id = store.enter(member(A))
    store.invite(A, B)
    store.accept(jam_id, member(B))
    with pytest.raises(JamError):
        store.invite(A, B)


def test_aceptar_otra_jam_te_saca_de_la_anterior(store):
    first = store.enter(member(A))
    second = store.enter(member(B))
    store.invite(B, A)
    store.accept(second, member(A))
    assert first not in store.jams  # A era la única: su jam se eliminó
    assert [m["id"] for m in store.state(B)["jam"]["members"]] == [B, A]


def test_el_outfit_de_uno_lo_ven_los_demas(store):
    jam_id = store.enter(member(A))
    store.invite(A, B)
    store.accept(jam_id, member(B))
    store.set_outfit(B, [{"id": "g1", "type": "tshirt"}], "v1")
    seen_by_a = {m["id"]: m for m in store.state(A)["jam"]["members"]}
    assert seen_by_a[B]["worn"] == [{"id": "g1", "type": "tshirt"}]
    assert seen_by_a[B]["avatarVersion"] == "v1" and seen_by_a[B]["you"] is False
    assert store.worn_ids(B) == {"g1"}
    assert store.same_jam(A, B) and not store.same_jam(A, C)


def test_quien_deja_de_dar_senales_sale_solo(store, clock):
    jam_id = store.enter(member(A))
    store.invite(A, B)
    store.accept(jam_id, member(B))
    clock.now += jam.MEMBER_TIMEOUT - 1
    store.state(A)  # A sigue consultando
    clock.now += 5
    assert [m["id"] for m in store.state(A)["jam"]["members"]] == [A]
    clock.now += jam.MEMBER_TIMEOUT + 1
    assert store.state(C)["jam"] is None and store.jams == {}


def test_las_invitaciones_caducan_y_se_pueden_rechazar(store, clock):
    jam_id = store.enter(member(A))
    store.invite(A, B)
    store.invite(A, C)
    store.decline(jam_id, C)
    assert store.state(C)["invites"] == []
    clock.now += jam.INVITE_TTL - 1
    store.state(A)
    assert store.state(B)["invites"]
    clock.now += 2
    store.state(A)
    assert store.state(B)["invites"] == []


def test_el_chat_lo_ven_los_miembros_y_solo_llega_lo_nuevo(store):
    jam_id = store.enter(member(A))
    store.send_message(A, "  hola  ")
    store.invite(A, B)
    store.accept(jam_id, member(B))
    store.send_message(B, "qué tal")
    history = store.state(B)["jam"]["messages"]  # quien llega después ve todo el historial
    assert [(m["text"], m["name"], m["you"]) for m in history] == [("hola", "N1", False), ("qué tal", "N2", True)]
    assert history[0]["at"] > 0
    assert [m["text"] for m in store.state(A, after=history[0]["id"])["jam"]["messages"]] == ["qué tal"]


def test_el_chat_rechaza_vacios_largos_y_a_quien_no_esta(store):
    with pytest.raises(JamError) as error:
        store.send_message(A, "hola")
    assert error.value.status == 404
    store.enter(member(A))
    for bad in ("   ", "x" * (jam.MAX_MESSAGE + 1)):
        with pytest.raises(JamError):
            store.send_message(A, bad)
    for n in range(jam.MAX_HISTORY + 5):
        store.send_message(A, str(n))
    messages = store.state(A)["jam"]["messages"]
    assert len(messages) == jam.MAX_HISTORY and messages[0]["text"] == "5"


def test_el_chat_se_borra_con_la_jam(store):
    store.enter(member(A))
    store.send_message(A, "secreto")
    store.leave(A)
    store.enter(member(A))
    assert store.state(A)["jam"]["messages"] == []


def test_voz_las_senales_llegan_solo_al_destinatario_y_se_borran_al_recibirlas(store):
    jam_id = store.enter(member(A))
    with pytest.raises(JamError):
        store.signal(A, B, "offer", "sdp")  # B no está en la jam
    store.invite(A, B)
    store.accept(jam_id, member(B))
    store.set_mic(A, True)
    store.signal(A, B, "offer", "sdp-1")
    assert store.state(A)["jam"]["signals"] == []
    seen = store.state(B)["jam"]
    assert [(s["from"], s["type"], s["sdp"]) for s in seen["signals"]] == [(A, "offer", "sdp-1")]
    assert {m["id"]: m["mic"] for m in seen["members"]} == {A: True, B: False}
    # Sigue pendiente hasta que confirma que le llegó.
    assert store.state(B)["jam"]["signals"]
    assert store.state(B, signal_after=seen["signals"][0]["id"])["jam"]["signals"] == []
    assert store.state(B)["jam"]["signals"] == []


# ---------- HTTP: el router con la identidad y la base reemplazadas ----------
@pytest.fixture
def web(store, monkeypatch):
    people = {"a": A, "b": B}
    me = {"who": "a"}
    app = FastAPI()
    app.include_router(jam.router)
    app.dependency_overrides[_connection] = lambda: None
    app.dependency_overrides[current_person] = lambda: {"id": 1 if me["who"] == "a" else 2, "uuid": people[me["who"]]}
    monkeypatch.setattr(jam, "store", store)
    monkeypatch.setattr(jam, "_member_of", lambda db, person: member(person["uuid"]))
    monkeypatch.setattr(jam, "are_friends", lambda db, a, b: True)
    monkeypatch.setattr(jam, "_publish_outfit", lambda db, person, ids: jam._call(
        store.set_outfit, person["uuid"], [{"id": g, "type": "tshirt"} for g in ids], None))
    return TestClient(app), me


def test_http_flujo_completo(web):
    http, me = web
    assert http.get("/jam").json()["jam"] is None
    assert http.put("/jam/outfit", json={"garment_ids": []}).status_code == 404  # sin jam
    created = http.post("/jam").json()["jam"]
    assert created["members"][0]["you"] is True
    # B no puede entrar sin invitación.
    me["who"] = "b"
    assert http.post(f"/jam/{created['id']}/join").status_code == 404
    me["who"] = "a"
    assert http.post("/jam/invite/not-a-uuid").status_code == 404


def test_http_los_modelos_solo_se_sirven_dentro_de_la_jam(web):
    http, me = web
    http.post("/jam")
    assert http.get(f"/jam/members/{B}/avatar").status_code == 403  # B no está en mi jam
    assert http.get(f"/jam/members/{A}/garments/{B}").status_code == 403  # prenda que no lleva puesta
    assert http.get("/jam/members/xx/avatar").status_code == 404
    me["who"] = "b"
    assert http.get(f"/jam/members/{A}/avatar").status_code == 403  # B no está en ninguna jam


def test_http_chat(web):
    http, me = web
    assert http.post("/jam/chat", json={"text": "hola"}).status_code == 404  # sin jam
    http.post("/jam")
    assert http.post("/jam/chat", json={"text": "hola"}).status_code == 204
    assert http.post("/jam/chat", json={"text": "   "}).status_code == 422
    assert http.post("/jam/chat", json={"text": "x" * 301}).status_code == 422
    messages = http.get("/jam").json()["jam"]["messages"]
    assert [m["text"] for m in messages] == ["hola"]
    assert http.get(f"/jam?after={messages[0]['id']}").json()["jam"]["messages"] == []
    me["who"] = "b"  # quien no está en la jam no ve el chat
    assert http.get("/jam").json()["jam"] is None


def test_http_voz(web):
    http, me = web
    assert http.put("/jam/mic", json={"on": True}).status_code == 404  # sin jam
    jam_id = http.post("/jam").json()["jam"]["id"]
    assert http.put("/jam/mic", json={"on": True}).status_code == 204
    offer = {"type": "offer", "sdp": "v=0"}
    assert http.post(f"/jam/signal/{B}", json=offer).status_code == 403  # B no está
    jam.store.invite(A, B)
    jam.store.accept(jam_id, member(B))
    assert http.post(f"/jam/signal/{B}", json=offer).status_code == 204
    assert http.post(f"/jam/signal/{B}", json={"type": "otro", "sdp": "v=0"}).status_code == 422
    me["who"] = "b"
    pending = http.get("/jam").json()["jam"]["signals"]
    assert [s["from"] for s in pending] == [A]
    assert http.get(f"/jam?signal_after={pending[0]['id']}").json()["jam"]["signals"] == []
