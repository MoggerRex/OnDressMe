"""Perfil, personas, tiendas, amistades y planes (MySQL real)."""

import pytest

from app.tests.conftest import image, register

PNG = image()


def switch(client, username, account_type="personal"):
    client.cookies.clear()
    return register(client, username, account_type)


def login_as(client, username):
    client.cookies.clear()
    response = client.post("/api/auth/login", json={"email": f"{username}@example.com", "password": "correct horse battery"})
    assert response.status_code == 200


# --- Perfil -----------------------------------------------------------------------------------------


def test_edit_own_profile(client):
    register(client, "bob")
    switch(client, "ana")
    profile = client.get("/api/profile").json()
    assert profile["username"] == "ana" and profile["birth_date"] == "2000-05-01" and profile["photo_url"] is None

    changed = client.patch("/api/profile", json={"name": "Ana María", "height_cm": "171.5"}).json()
    assert changed["name"] == "Ana María" and changed["height_cm"] == "171.5"
    assert client.patch("/api/profile", json={"username": "bob"}).status_code == 409
    assert client.patch("/api/profile", json={"birth_date": "2015-01-01"}).status_code == 422
    assert client.patch("/api/profile", json={"description": "hi"}).status_code == 422
    assert client.patch("/api/profile", json={"name": None}).status_code == 422
    assert client.get("/api/auth/me").json()["person"]["name"] == "Ana María"


def test_photo_and_banner(client):
    register(client)
    assert client.put("/api/profile/photo", files={"image": ("a.png", b"nope", "image/png")}).status_code == 422
    assert client.put("/api/profile/banner", files={"image": ("b.png", PNG, "image/png")}).status_code == 204
    profile = client.get("/api/profile").json()
    assert profile["banner_url"].startswith("/api/people/ana/banner?v=")
    # Un color quita la imagen de banner (la base no permite ambos), y viceversa.
    profile = client.patch("/api/profile", json={"banner_color_hex": "#AABBCC"}).json()
    assert profile["banner_color_hex"] == "#aabbcc" and profile["banner_url"] is None

    client.put("/api/profile/photo", files={"image": ("a.png", PNG, "image/png")})
    url = client.get("/api/profile").json()["photo_url"]
    assert client.get(url).headers["content-type"] == "image/webp"
    client.cookies.clear()
    assert client.get(url).status_code == 401  # fotos de personas: solo con sesión
    login_as(client, "ana")
    assert client.delete("/api/profile/photo").status_code == 204
    assert client.get("/api/profile").json()["photo_url"] is None


def test_store_profile_is_public(client):
    store = switch(client, "shop", "store")
    assert client.patch("/api/profile", json={"username": "x"}).status_code == 422
    assert client.patch("/api/profile", json={"description": "Vintage"}).json()["description"] == "Vintage"
    client.put("/api/profile/photo", files={"image": ("s.png", PNG, "image/png")})
    client.cookies.clear()
    uuid = store["store"]["uuid"]
    page = client.get(f"/api/stores/{uuid}").json()
    assert page["name"] == "Shop" and page["is_favorite"] is None
    assert client.get(page["photo_url"]).status_code == 200
    assert [s["name"] for s in client.get("/api/stores?q=sho").json()] == ["Shop"]


def test_search_and_view_people(client):
    register(client, "bob")
    switch(client, "ana")
    assert [p["username"] for p in client.get("/api/people?q=bo").json()] == ["bob"]
    assert client.get("/api/people?q=an").json() == []  # nunca a uno mismo
    assert client.get("/api/people/bob").json()["relation"] == "none"
    assert client.get("/api/people/nobody").status_code == 404
    client.cookies.clear()
    assert client.get("/api/people/bob").status_code == 401


# --- Amistades -------------------------------------------------------------------------------------


@pytest.fixture
def trio(client):
    for name in ("bob", "eva", "ana"):
        switch(client, name)
    return client  # con la sesión de ana


def test_friend_request_flow(trio):
    client = trio
    assert client.post("/api/friends/ana").status_code == 422
    assert client.post("/api/friends/bob").json() == {"relation": "request_sent"}
    assert client.post("/api/friends/bob").status_code == 409
    assert [p["username"] for p in client.get("/api/friends/requests").json()["sent"]] == ["bob"]

    login_as(client, "bob")
    assert client.get("/api/people/ana").json()["relation"] == "request_received"
    assert client.post("/api/friends/ana/reject").status_code == 204
    assert client.get("/api/friends/requests").json()["received"] == []

    login_as(client, "ana")
    assert client.get("/api/people/bob").json()["relation"] == "request_sent"  # no se entera del rechazo
    assert client.delete("/api/friends/bob").status_code == 204  # cancela la solicitud

    # Si el otro ya te la había enviado, pedirla de vuelta la acepta.
    client.post("/api/friends/eva")
    login_as(client, "eva")
    assert client.post("/api/friends/ana").json() == {"relation": "friends"}
    assert [p["username"] for p in client.get("/api/friends").json()] == ["ana"]


def test_request_after_rejection_goes_back_to_pending(trio):
    client = trio
    client.post("/api/friends/bob")
    login_as(client, "bob")
    client.post("/api/friends/ana/reject")
    assert client.post("/api/friends/ana").json() == {"relation": "request_sent"}
    login_as(client, "ana")
    assert client.post("/api/friends/bob/accept").status_code == 204
    assert client.get("/api/people/bob").json()["relation"] == "friends"


def test_stores_cannot_use_social(client):
    switch(client, "shop", "store")
    assert client.get("/api/friends").status_code == 403


# --- Planes -----------------------------------------------------------------------------------------


def befriend(client, a, b):
    login_as(client, a)
    client.post(f"/api/friends/{b}")
    login_as(client, b)
    assert client.post(f"/api/friends/{a}/accept").status_code == 204


def outfit(client, private=True):
    garment = client.post("/api/garments", json={"name": "Tee", "garment_type": "tshirt"}).json()["uuid"]
    made = client.post("/api/outfits", json={"name": "Party", "items": [{"garment": garment}]}).json()
    client.put(f"/api/outfits/{made['uuid']}/image", files={"image": ("o.png", PNG, "image/png")})
    return made["uuid"]


def test_plan_flow(trio):
    client = trio
    befriend(client, "ana", "bob")
    login_as(client, "ana")
    host_outfit = outfit(client)
    body = {"title": "Cumpleaños", "starts_at": "2030-01-10T20:00:00-06:00", "outfit": host_outfit, "invite": ["bob"]}
    assert client.post("/api/plans", json=body | {"invite": ["eva"]}).status_code == 422  # no es amiga
    plan = client.post("/api/plans", json=body).json()
    assert plan["starts_at"] == "2030-01-11T02:00:00" and plan["is_host"] is True  # guardado en UTC
    assert [(p["person"]["username"], p["status"]) for p in plan["participants"]] == [("bob", "invited")]

    login_as(client, "eva")
    assert client.get(f"/api/plans/{plan['uuid']}").status_code == 404  # no está en el plan

    login_as(client, "bob")
    assert client.patch(f"/api/plans/{plan['uuid']}", json={"title": "x"}).status_code == 403
    guest_outfit = outfit(client)
    answered = client.post(f"/api/plans/{plan['uuid']}/respond", json={"status": "accepted", "outfit": guest_outfit}).json()
    assert answered["participants"][0]["status"] == "accepted"
    # Los del plan ven las capturas de los outfits elegidos; con su propia URL.
    assert client.get(answered["outfit"]["image_url"]).status_code == 200
    assert client.get(f"/api/outfits/{host_outfit}/image").status_code == 404  # fuera del plan, no
    assert [p["title"] for p in client.get("/api/plans").json()] == ["Cumpleaños"]

    login_as(client, "ana")
    assert client.patch(f"/api/plans/{plan['uuid']}", json={"title": "Cumple"}).json()["title"] == "Cumple"
    assert client.delete("/api/friends/bob").status_code == 204  # sin amistad, sin invitación
    assert client.get(f"/api/plans/{plan['uuid']}").json()["participants"] == []
    assert client.delete(f"/api/plans/{plan['uuid']}").status_code == 204
    assert client.get("/api/plans").json() == []


def test_guest_can_leave_plan(trio):
    client = trio
    befriend(client, "ana", "bob")
    login_as(client, "ana")
    plan = client.post("/api/plans", json={"title": "Cine", "starts_at": "2030-01-01T18:00:00Z", "invite": ["bob"]}).json()
    login_as(client, "bob")
    assert client.delete(f"/api/plans/{plan['uuid']}/participants/ana").status_code == 403  # solo el anfitrión quita a otros
    assert client.delete(f"/api/plans/{plan['uuid']}/participants/bob").status_code == 204
    assert client.get("/api/plans").json() == []
