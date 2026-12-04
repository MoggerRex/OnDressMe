"""Marketplace: publicaciones, fotos, feed y favoritos (MySQL real)."""

from app.tests.conftest import image, register

PNG = image()
BODY = {"title": "Denim jacket", "description": "Barely used", "garment_type": "jacket",
        "size": {"kind": "clothing", "code": "M"}, "item_condition": "like_new", "price": "450.00"}


def switch(client, username, account_type="personal"):
    client.cookies.clear()
    return register(client, username, account_type)


def publish(client, **changes):
    listing = client.post("/api/listings", json=BODY | changes)
    assert listing.status_code == 201, listing.text
    uuid = listing.json()["uuid"]
    assert client.post(f"/api/listings/{uuid}/photos", files={"image": ("p.png", PNG, "image/png")}).status_code == 201
    published = client.patch(f"/api/listings/{uuid}", json={"status": "published"})
    assert published.status_code == 200, published.text
    return published.json()


def test_create_publish_and_feed(client):
    register(client)
    draft = client.post("/api/listings", json=BODY).json()
    assert draft["status"] == "draft" and draft["is_mine"] is True and draft["photos"] == []
    # Sin foto no se publica; tampoco mostrando un teléfono que la cuenta no tiene.
    assert client.patch(f"/api/listings/{draft['uuid']}", json={"status": "published"}).status_code == 422
    assert client.post("/api/listings", json=BODY | {"status": "published"}).status_code == 422
    assert client.post("/api/listings", json=BODY | {"shows_email": False}).status_code == 422  # sin contacto

    listing = publish(client)
    assert listing["status"] == "published" and len(listing["photos"]) == 1
    assert listing["seller"] == {"type": "personal", "name": "Ana", "username": "ana", "store_uuid": None, "photo_url": None}

    client.cookies.clear()
    public = client.get("/api/listings").json()
    assert [x["title"] for x in public] == ["Denim jacket"] and public[0]["contact"] is None
    assert public[0]["is_favorite"] is None and public[0]["garment"] is None
    assert client.get(public[0]["photos"][0]).headers["content-type"] == "image/webp"
    assert client.get("/api/listings?category=top").json() == []
    assert len(client.get("/api/listings?category=outerwear&max_price=500&seller=ana").json()) == 1
    assert client.get("/api/listings?min_price=451").json() == []
    assert client.get(f"/api/listings/{draft['uuid']}").status_code == 404  # borrador: solo quien vende

    switch(client, "bob")
    seen = client.get(f"/api/listings/{listing['uuid']}").json()
    assert seen["contact"] == {"email": "ana@example.com", "phone": None} and seen["is_mine"] is False
    assert client.patch(f"/api/listings/{listing['uuid']}", json={"price": "1"}).status_code == 404


def test_from_garment_copies_closet_data(client):
    register(client)
    garment = client.post("/api/garments", json={"name": "Black boots", "garment_type": "shoes", "brand": "Acme",
                                                 "size": {"kind": "shoes", "code": "25.5"}}).json()
    listing = client.post("/api/listings", json={"garment": garment["uuid"], "description": "ok",
                                                 "item_condition": "good", "price": "300"}).json()
    assert (listing["title"], listing["garment_type"]["code"], listing["size"], listing["brand"]) == (
        "Black boots", "shoes", {"kind": "shoes", "code": "25.5"}, "Acme")
    assert listing["garment"] == garment["uuid"]
    switch(client, "bob")  # la prenda de otra persona no existe para bob
    assert client.post("/api/listings", json={"garment": garment["uuid"], "description": "x",
                                              "item_condition": "good", "price": "1"}).status_code == 404


def test_status_rules_and_photos(client):
    register(client)
    listing = publish(client)
    url = f"/api/listings/{listing['uuid']}"
    assert client.delete(f"{url}/photos/0").status_code == 422  # la única foto de una publicada
    client.post(f"{url}/photos", files={"image": ("p.png", PNG, "image/png")})
    assert client.delete(f"{url}/photos/0").status_code == 204
    assert client.patch(url, json={"status": "draft"}).status_code == 422
    assert client.patch(url, json={"status": "withdrawn"}).json()["status"] == "withdrawn"
    assert client.patch(url, json={"status": "published"}).json()["status"] == "published"
    assert client.patch(url, json={"status": "sold"}).json()["status"] == "sold"
    assert client.patch(url, json={"price": "10"}).status_code == 422  # vendida: final
    assert [x["status"] for x in client.get("/api/listings/mine").json()] == ["sold"]
    assert client.get("/api/listings").json() == []  # el feed solo muestra las publicadas
    assert client.delete(url).status_code == 204
    assert client.get("/api/listings/mine").json() == []


def test_store_sells_and_favorites(client):
    store = switch(client, "shop", "store")
    listing = publish(client)
    assert listing["seller"]["type"] == "store" and listing["seller"]["store_uuid"] == store["store"]["uuid"]
    assert client.get("/api/favorites/listings").status_code == 403  # las tiendas no tienen favoritos

    switch(client, "ana")
    assert client.put(f"/api/favorites/listings/{listing['uuid']}").status_code == 204
    assert client.put(f"/api/favorites/listings/{listing['uuid']}").status_code == 204  # idempotente
    assert [x["is_favorite"] for x in client.get("/api/favorites/listings").json()] == [True]
    assert client.get(f"/api/listings?store={store['store']['uuid']}").json()[0]["is_favorite"] is True
    assert client.put(f"/api/favorites/stores/{store['store']['uuid']}").status_code == 204
    assert [s["name"] for s in client.get("/api/favorites/stores").json()] == ["Shop"]
    assert client.get(f"/api/stores/{store['store']['uuid']}").json()["is_favorite"] is True
    assert client.delete(f"/api/favorites/listings/{listing['uuid']}").status_code == 204
    assert client.get("/api/favorites/listings").json() == []


def test_cannot_favorite_own_listing(client):
    register(client)
    listing = publish(client)
    assert client.put(f"/api/favorites/listings/{listing['uuid']}").status_code == 422
