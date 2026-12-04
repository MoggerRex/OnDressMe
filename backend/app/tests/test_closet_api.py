"""API del clóset contra MySQL real (fixtures en conftest.py)."""

import pytest
from sqlalchemy import select

from app.core import config
from app.database.models import Garment, GarmentType, Listing, Outfit, OutfitGarment, Person, Size
from app.tests.conftest import register

TEE = {"name": "White tee", "garment_type": "tshirt", "size": {"kind": "clothing", "code": "M"},
       "primary_color_hex": "#FFFFFF", "seasons": ["summer", "spring"], "styles": ["minimal"]}


def create(client, **changes):
    response = client.post("/api/garments", json=TEE | changes)
    assert response.status_code == 201, response.text
    return response.json()


def test_catalog_is_public(client):
    body = client.get("/api/catalog").json()
    assert len(body["garment_types"]) == 10 and len(body["categories"]) == 5
    assert {"kind": "clothing", "code": "M"} in body["sizes"]
    tshirt = next(t for t in body["garment_types"] if t["code"] == "tshirt")
    assert tshirt == {"code": "tshirt", "name": "T-shirt", "category": "top", "slot": "torso", "has_3d": True}


def test_closet_needs_a_personal_account(client):
    assert client.get("/api/garments").status_code == 401
    register(client, "shop", account_type="store")
    assert client.get("/api/garments").status_code == 403


def test_create_and_list(client):
    register(client)
    tee = create(client)
    assert tee["primary_color_hex"] == "#ffffff"  # normalizado a minúsculas
    assert tee["garment_type"]["category"] == "top" and tee["fit"] == "regular"
    assert tee["seasons"] == ["spring", "summer"] and tee["model_status"] == "processing"
    assert "id" not in tee and "person_id" not in tee

    earrings = create(client, name="Hoops", garment_type="earrings", size={"kind": "one_size", "code": "ONE"},
                      seasons=[], styles=[], is_favorite=True)
    assert earrings["model_status"] == "unsupported"  # sin pipeline 3D para aretes

    assert [g["name"] for g in client.get("/api/garments").json()] == ["Hoops", "White tee"]  # recientes primero
    assert [g["name"] for g in client.get("/api/garments?category=top").json()] == ["White tee"]
    assert [g["name"] for g in client.get("/api/garments?favorite=true").json()] == ["Hoops"]
    assert [g["name"] for g in client.get("/api/garments?season=summer").json()] == ["White tee"]
    assert client.get(f"/api/garments/{tee['uuid']}").json()["name"] == "White tee"


@pytest.mark.parametrize(
    "changes",
    [
        {"garment_type": "kimono"},
        {"size": {"kind": "shoes", "code": "25"}},  # talla de zapato en una playera
        {"primary_color_hex": None, "secondary_color_hex": "#000000"},
        {"primary_color_hex": "white"},
        {"seasons": ["monsoon"]},
        {"fit": "baggy"},
        {"name": ""},
        {"person_id": 1},  # campos desconocidos se rechazan
    ],
)
def test_create_rejects_invalid(client, changes):
    register(client)
    assert client.post("/api/garments", json=TEE | changes).status_code == 422


def test_shoes_use_shoe_sizes(client):
    register(client)
    assert create(client, name="Sneakers", garment_type="shoes", size={"kind": "shoes", "code": "25.5"})["size"]["code"] == "25.5"


def test_patch_changes_only_what_is_sent(client):
    register(client)
    tee = create(client, brand="Acme")
    url = f"/api/garments/{tee['uuid']}"

    body = client.patch(url, json={"is_favorite": True, "brand": None}).json()
    assert body["is_favorite"] is True and body["brand"] is None
    assert body["name"] == "White tee" and body["seasons"] == ["spring", "summer"]  # sin cambios

    assert client.patch(url, json={"seasons": []}).json()["seasons"] == []
    assert client.patch(url, json={"name": None}).status_code == 422
    # Cambiar a zapatos con la talla M de ropa que ya tiene: inválido.
    assert client.patch(url, json={"garment_type": "shoes"}).status_code == 422
    assert client.patch(url, json={"garment_type": "shoes", "size": None}).json()["garment_type"]["code"] == "shoes"


def test_other_people_cannot_see_my_garments(client):
    register(client, "ana")
    tee = create(client)
    client.cookies.clear()
    register(client, "bob")
    url = f"/api/garments/{tee['uuid']}"
    assert client.get("/api/garments").json() == []
    assert client.get(url).status_code == 404  # 404 y no 403: ni siquiera confirma que existe
    assert client.patch(url, json={"name": "Mine now"}).status_code == 404
    assert client.delete(url).status_code == 404


def test_delete_updates_outfits_and_listings(client, db, tmp_path):
    original_storage = config.settings.private_storage_path
    object.__setattr__(config.settings, "private_storage_path", tmp_path)
    try:
        register(client)
        tee, pants = create(client), create(client, name="Pants", garment_type="pants")
        rows = {g.name: g for g in db.scalars(select(Garment))}
        (tmp_path / "outfits").mkdir()
        (tmp_path / "outfits/friday.webp").write_bytes(b"img")
        outfit = Outfit(person_id=rows["Pants"].person_id, name="Friday", image_path="outfits/friday.webp",
                        items=[OutfitGarment(garment=rows["White tee"]), OutfitGarment(garment=rows["Pants"])])
        account_id = db.scalar(select(Person.account_id).where(Person.id == rows["Pants"].person_id))
        listing = Listing(account_id=account_id, garment_id=rows["White tee"].id, title="Tee",
                          description="x", garment_type_id=db.scalar(select(GarmentType.id).where(GarmentType.code == "tshirt")),
                          size_id=db.scalar(select(Size.id).where(Size.code == "M")), item_condition="good", price=100,
                          status="published")
        db.add_all([outfit, listing])
        db.flush()

        first = client.delete(f"/api/garments/{tee['uuid']}").json()
        assert first == {"outfits_updated": 1, "outfits_deleted": 0, "listings_withdrawn": 1}
        db.refresh(outfit)
        db.refresh(listing)
        assert outfit.deleted_at is None and outfit.image_path is None  # sigue con el pantalón, sin captura vieja
        assert not (tmp_path / "outfits/friday.webp").exists()
        assert listing.status == "withdrawn"
        assert client.get(f"/api/garments/{tee['uuid']}").status_code == 404
        assert [g["name"] for g in client.get("/api/garments").json()] == ["Pants"]

        second = client.delete(f"/api/garments/{pants['uuid']}").json()
        assert second["outfits_deleted"] == 1  # ya no le queda ninguna prenda activa
        db.refresh(outfit)
        assert outfit.deleted_at is not None
        assert len(list(db.scalars(select(OutfitGarment)))) == 2  # los enlaces se conservan para poder restaurar
    finally:
        object.__setattr__(config.settings, "private_storage_path", original_storage)
