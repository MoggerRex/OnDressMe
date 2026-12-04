"""API de outfits contra MySQL real (fixtures en conftest.py)."""

import pytest

from app.core import config
from app.tests.conftest import register

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def private_dir(tmp_path):
    original = config.settings.private_storage_path
    object.__setattr__(config.settings, "private_storage_path", tmp_path)
    yield tmp_path
    object.__setattr__(config.settings, "private_storage_path", original)


def garment(client, name, garment_type="tshirt"):
    response = client.post("/api/garments", json={"name": name, "garment_type": garment_type})
    assert response.status_code == 201, response.text
    return response.json()["uuid"]


@pytest.fixture
def closet(client):
    register(client)
    return {"tee": garment(client, "Tee"), "jacket": garment(client, "Jacket", "jacket"), "pants": garment(client, "Pants", "pants")}


def create(client, closet, **changes):
    body = {"name": "Friday", "occasion": "weekend",
            "items": [{"garment": closet["jacket"], "layer": 1}, {"garment": closet["tee"]}, {"garment": closet["pants"]}]}
    response = client.post("/api/outfits", json=body | changes)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_list_and_get(client, closet):
    outfit = create(client, closet)
    assert outfit["occasion"] == "weekend" and outfit["has_image"] is False
    # Ordenadas de abajo hacia arriba; la chamarra (capa 1) al final.
    assert [(i["layer"], i["garment"]["name"]) for i in outfit["items"]][-1] == (1, "Jacket")
    assert [o["name"] for o in client.get("/api/outfits").json()] == ["Friday"]
    assert client.get("/api/outfits?occasion=work").json() == []
    assert client.get(f"/api/outfits/{outfit['uuid']}").json()["name"] == "Friday"


@pytest.mark.parametrize(
    "changes",
    [
        {"items": []},
        {"occasion": "funeral"},
        {"items": [{"garment": "00000000-0000-7000-8000-000000000000"}]},
        {"items": [{"garment": "same", "layer": 300}]},
    ],
)
def test_create_rejects_invalid(client, closet, changes):
    if changes.get("items") and changes["items"][0]["garment"] == "same":
        changes = {"items": [{"garment": closet["tee"], "layer": 300}]}
    assert client.post("/api/outfits", json={"name": "x"} | changes).status_code == 422


def test_same_garment_twice_is_rejected(client, closet):
    body = {"name": "x", "items": [{"garment": closet["tee"]}, {"garment": closet["tee"], "layer": 1}]}
    assert client.post("/api/outfits", json=body).status_code == 422


def test_cannot_use_someone_elses_garment(client, closet):
    client.cookies.clear()
    register(client, "bob")
    body = {"name": "Stolen", "items": [{"garment": closet["tee"]}]}
    response = client.post("/api/outfits", json=body)
    assert response.status_code == 422 and "Unknown garment" in response.json()["detail"]


def test_patch_items_replaces_list_and_drops_image(client, closet, private_dir):
    outfit = create(client, closet)
    url = f"/api/outfits/{outfit['uuid']}"
    assert client.put(f"{url}/image", files={"image": ("x.png", PNG, "image/png")}).status_code == 204
    assert client.get(url).json()["has_image"] is True

    renamed = client.patch(url, json={"name": "Saturday", "occasion": None}).json()
    assert renamed["name"] == "Saturday" and renamed["occasion"] is None and renamed["has_image"] is True

    changed = client.patch(url, json={"items": [{"garment": closet["tee"]}]}).json()
    assert [i["garment"]["name"] for i in changed["items"]] == ["Tee"]
    assert changed["has_image"] is False  # la captura mostraba otras prendas
    assert not any(private_dir.rglob("*.png"))


def test_image_is_private_and_validated(client, closet, private_dir):
    outfit = create(client, closet)
    url = f"/api/outfits/{outfit['uuid']}/image"
    assert client.get(url).status_code == 404
    assert client.put(url, files={"image": ("x.png", b"not an image", "image/png")}).status_code == 422
    assert client.put(url, files={"image": ("../../evil.png", PNG, "image/png")}).status_code == 204
    assert (private_dir / "outfits" / f"{outfit['uuid']}.png").exists()  # nombre elegido por el backend

    response = client.get(url)
    assert response.status_code == 200 and response.content == PNG
    assert response.headers["content-type"] == "image/png" and "private" in response.headers["cache-control"]

    client.cookies.clear()
    assert client.get(url).status_code == 401
    register(client, "bob")
    assert client.get(url).status_code == 404


def test_deleted_garment_is_hidden_and_delete_outfit(client, closet):
    outfit = create(client, closet)
    client.delete(f"/api/garments/{closet['pants']}")
    assert [i["garment"]["name"] for i in client.get(f"/api/outfits/{outfit['uuid']}").json()["items"]] == ["Tee", "Jacket"]

    assert client.delete(f"/api/outfits/{outfit['uuid']}").status_code == 204
    assert client.get("/api/outfits").json() == []
    assert client.get(f"/api/outfits/{outfit['uuid']}").status_code == 404
