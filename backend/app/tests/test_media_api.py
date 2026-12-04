"""Consentimientos, colorimetría guardada, avatar y fotos de prendas, incluido el viaje por el worker."""

import json

from app.tests.conftest import WORKER, image, register

WARM = {"skin": {"hex": "#c99a6e", "lightness": 60.0, "hue": 62.0, "warmth": 0.9, "lab": [60, 13, 25]}}
PNG = image()


# --- Consentimientos y colorimetría --------------------------------------------------------------


def test_consents_and_saved_colorimetry(client):
    register(client)
    assert [c["purpose"] for c in client.get("/api/consents").json()] == ["general"]
    body = {"features": WARM, "answers": {"veins": "green"}}
    assert client.put("/api/colorimetry/me", json=body).status_code == 403  # falta el consentimiento

    consent = client.post("/api/consents", json={"purpose": "face_photo"})
    assert consent.status_code == 201 and consent.json()["notice_version"]
    saved = client.put("/api/colorimetry/me", json=body).json()["result"]
    loaded = client.get("/api/colorimetry/me").json()["result"]
    # Se reconstruye igual a partir de lo guardado, sin foto ni colores detectados.
    for key in ("variant", "season", "undertone", "palette", "avoid", "best_color", "makeup", "description", "contrast"):
        assert loaded[key] == saved[key], key
    assert "detected" not in loaded and loaded["rules_version"]

    assert client.delete("/api/consents/general").status_code == 422
    assert client.delete("/api/consents/face_photo").json() == {"data_deleted": True}
    assert client.get("/api/colorimetry/me").status_code == 404  # revocar borra el resultado
    assert client.delete("/api/consents/face_photo").status_code == 404


def test_store_cannot_give_photo_consent(client):
    register(client, "shop", "store")
    assert client.post("/api/consents", json={"purpose": "face_photo"}).status_code == 403


# --- Avatar ----------------------------------------------------------------------------------------


def start_avatar(client):
    client.post("/api/consents", json={"purpose": "body_photo_avatar"})
    response = client.post("/api/avatar", files={"image": ("body.jpg", image(extension=".jpg"), "image/jpeg")})
    assert response.status_code == 202, response.text
    return response.json()["job_id"]


def test_avatar_round_trip_through_worker(client, redis, private_dir):
    register(client)
    assert client.post("/api/avatar", files={"image": ("b.png", PNG, "image/png")}).status_code == 403
    job_id = start_avatar(client)
    assert client.get("/api/avatar").json()["status"] == "processing"
    assert client.post("/api/avatar", files={"image": ("b.png", PNG, "image/png")}).status_code == 409

    message = json.loads(redis.lists["avatar_jobs"][0])
    job_input = message["input"]
    assert job_input["storage"] == "private" and job_input["height_cm"] == 165.0
    photo = private_dir / job_input["asset_refs"][0]
    assert photo.exists() and photo.suffix == ".webp"

    # El worker baja la foto, sube el modelo y reporta el resultado.
    worker = client.__class__(client.app)  # sin la cookie de la persona
    assert worker.get(f"/api/internal/jobs/{job_id}/inputs/0").status_code == 401
    assert worker.get(f"/api/internal/jobs/{job_id}/inputs/0", headers=WORKER).content[8:12] == b"WEBP"
    assert worker.put(f"/api/internal/jobs/{job_id}/outputs/../x.glb", content=b"x", headers=WORKER).status_code in (404, 422)
    assert worker.put(f"/api/internal/jobs/{job_id}/outputs/model.glb", content=b"glTF-model", headers=WORKER).status_code == 204
    result = {"status": "completed", "result": {"asset_refs": ["model.glb"], "shape_source": "photo", "body_fingerprint": "a" * 64}}
    assert worker.post(f"/api/internal/jobs/{job_id}/result", json=result, headers=WORKER).status_code == 200

    assert not photo.exists()  # la foto de cuerpo se borra al terminar
    avatar = client.get("/api/avatar").json()
    assert avatar["status"] == "ready" and avatar["shape_source"] == "photo"
    assert client.get(avatar["model_url"]).content == b"glTF-model"
    # El job solo lo ve su dueño.
    assert client.get(f"/api/jobs/{job_id}").json()["status"] == "completed"
    assert worker.get(f"/api/jobs/{job_id}").status_code == 404

    adjusted = client.patch("/api/avatar", json={"waist_factor": "1.10", "bust_cm": "2.5"}).json()
    assert adjusted["waist_factor"] == "1.10" and adjusted["bust_cm"] == "2.50"
    assert client.patch("/api/avatar", json={"waist_factor": "2.00"}).status_code == 422

    # Revocar el consentimiento borra el avatar y sus archivos.
    assert client.delete("/api/consents/body_photo_avatar").json() == {"data_deleted": True}
    assert client.get("/api/avatar").status_code == 404
    assert not any(private_dir.rglob("model.glb"))


def test_failed_avatar_also_deletes_photo(client, redis, private_dir):
    register(client)
    job_id = start_avatar(client)
    failed = {"status": "failed", "error": {"code": "no_person", "detail": "No body found"}}
    assert client.post(f"/api/internal/jobs/{job_id}/result", json=failed, headers=WORKER).status_code == 200
    assert not any(private_dir.rglob("upload.webp"))
    assert client.get("/api/avatar").json()["status"] == "failed"


# --- Fotos de prendas ------------------------------------------------------------------------------


def test_garment_3d_photos(client, redis, private_dir):
    register(client)
    tee = client.post("/api/garments", json={"name": "Tee", "garment_type": "tshirt"}).json()
    url = f"/api/garments/{tee['uuid']}"
    started = client.put(f"{url}/photos", files={"front": ("f.png", PNG, "image/png"), "back": ("b.png", PNG, "image/png")})
    assert started.status_code == 202
    job_id = started.json()["job_id"]
    assert json.loads(redis.lists["garment_3d_jobs"][0])["input"]["garment_type"] == "tshirt"
    assert client.put(f"{url}/photos", files={"front": ("f.png", PNG, "image/png")}).status_code == 409

    for name in ("front_crop.webp", "back_crop.webp", "model.glb"):
        assert client.put(f"/api/internal/jobs/{job_id}/outputs/{name}", content=b"data", headers=WORKER).status_code == 204
    done = {"status": "completed", "result": {"asset_refs": [], "metrics": {"seconds": 40}}}
    client.post(f"/api/internal/jobs/{job_id}/result", json=done, headers=WORKER)

    garment = client.get(url).json()
    assert garment["model_status"] == "ready" and garment["front_url"] and garment["back_url"] and garment["model_url"]
    assert client.get(garment["model_url"]).content == b"data"
    assert not any(private_dir.rglob("upload_*.webp"))  # las fotos originales se borran


def test_garment_without_3d_keeps_photos_as_crops(client, redis):
    register(client)
    cap = client.post("/api/garments", json={"name": "Cap", "garment_type": "cap"}).json()
    started = client.put(f"/api/garments/{cap['uuid']}/photos", files={"front": ("f.png", PNG, "image/png")}).json()
    assert started == {"job_id": None, "status": "completed"}
    garment = client.get(f"/api/garments/{cap['uuid']}").json()
    assert garment["model_status"] == "unsupported" and garment["front_url"] and garment["model_url"] is None
    assert client.get(garment["front_url"]).headers["content-type"] == "image/webp"
    assert "garment_3d_jobs" not in redis.lists


def test_restore_garment(client):
    register(client)
    tee = client.post("/api/garments", json={"name": "Tee", "garment_type": "tshirt"}).json()
    assert client.post(f"/api/garments/{tee['uuid']}/restore").status_code == 404  # no está borrada
    client.delete(f"/api/garments/{tee['uuid']}")
    assert client.post(f"/api/garments/{tee['uuid']}/restore").json()["name"] == "Tee"
    assert [g["name"] for g in client.get("/api/garments").json()] == ["Tee"]


def test_outfit_suggestion_job_needs_session(client, redis):
    assert client.post("/api/outfits/jobs", json={}).status_code == 401
    register(client)
    job = client.post("/api/outfits/jobs", json={"preferences": {"occasion": "work"}})
    assert job.status_code == 202
    assert client.get(f"/api/jobs/{job.json()['job_id']}").json()["input"]["preferences"] == {"occasion": "work"}
