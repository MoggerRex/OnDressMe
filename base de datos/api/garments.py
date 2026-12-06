"""El clóset 3D de cada persona: prendas cosidas en su maniquí (GLB) con su miniatura."""
import hashlib
import json
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import CurrentPerson
from api.config import MAX_IMAGE_MB, MAX_MODEL_MB
from api.db import DB
from api.storage import absolute, person_folder, read_upload, remove_folder, write

router = APIRouter(prefix="/garments", tags=["clóset"])
# Tipo de prenda de la página -> garment_type.code del catálogo.
TYPE_CODES = {
    "tshirt": "tshirt", "tank": "tank_top", "longsleeve": "long_sleeve", "pants": "pants",
    "shorts": "shorts", "skirt": "skirt", "jacket": "jacket", "blazer": "blazer", "shoes": "shoes",
}
PAGE_TYPES = {code: page for page, code in TYPE_CODES.items()}
FITS = {"tight", "regular", "loose"}
IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG", b"RIFF")  # JPEG, PNG, WebP

_SELECT = """
    SELECT g.id, BIN_TO_UUID(g.uuid) AS uuid, g.name, gt.code AS type_code, g.fit, sz.code AS size,
           g.model_path, g.front_crop_path, g.pipeline_info, g.created_at
    FROM garment g
    JOIN garment_type gt ON gt.id = g.garment_type_id
    LEFT JOIN size sz ON sz.id = g.size_id
    WHERE g.person_id = :p AND g.deleted_at IS NULL AND g.model_status = 'ready'
"""


def _out(row) -> dict:
    info = json.loads(row["pipeline_info"]) if row["pipeline_info"] else {}
    return {
        "id": row["uuid"],
        "garmentType": PAGE_TYPES.get(row["type_code"], row["type_code"]),
        "name": row["name"],
        "detail": info.get("detail", ""),
        "category": info.get("category", ""),
        "bodyKey": info.get("body_key", ""),
        "sam3dId": info.get("sam3d_id", ""),  # su id en el servidor 3D (para borrar su caché)
        "size": row["size"],
        "fit": row["fit"],
        "hasImage": row["front_crop_path"] is not None,
        "createdAt": row["created_at"].isoformat() + "Z",
    }


def _garment(db: Connection, person: dict, garment_id: str):
    try:
        key = uuid.UUID(garment_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Garment not found.") from error
    row = db.execute(text(_SELECT + " AND g.uuid = :u"), {"p": person["id"], "u": key}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Garment not found.")
    return row


@router.get("")
def list_garments(person: CurrentPerson, db: DB) -> list[dict]:
    rows = db.execute(text(_SELECT + " ORDER BY g.created_at DESC"), {"p": person["id"]}).mappings().all()
    return [_out(row) for row in rows]


@router.get("/{garment_id}/model", response_class=FileResponse)
def get_model(garment_id: str, person: CurrentPerson, db: DB) -> FileResponse:
    return FileResponse(absolute(_garment(db, person, garment_id)["model_path"]), media_type="model/gltf-binary")


@router.get("/{garment_id}/image", response_class=FileResponse)
def get_image(garment_id: str, person: CurrentPerson, db: DB) -> FileResponse:
    return FileResponse(absolute(_garment(db, person, garment_id)["front_crop_path"]))


@router.post("", status_code=201)
async def create_garment(
    person: CurrentPerson,
    db: DB,
    model: Annotated[UploadFile, File()],
    garment_type: Annotated[str, Form()],
    name: Annotated[str, Form()],
    body_key: Annotated[str, Form()],
    fit: Annotated[str, Form()] = "regular",
    size: Annotated[str, Form()] = "",
    detail: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "",
    sam3d_id: Annotated[str, Form()] = "",
    image: Annotated[UploadFile | None, File()] = None,
) -> dict:
    type_id = db.execute(text("SELECT id FROM garment_type WHERE code = :c"),
                         {"c": TYPE_CODES.get(garment_type, "")}).scalar()
    if type_id is None:
        raise HTTPException(status_code=422, detail="Unknown garment type.")
    if not name.strip() or len(name) > 80 or not body_key or len(body_key) > 400:
        raise HTTPException(status_code=422, detail="Invalid garment data.")
    size_id = None
    if size and garment_type != "shoes":
        size_id = db.execute(text("SELECT id FROM size WHERE kind = 'clothing' AND code = :c"), {"c": size}).scalar()
        if size_id is None:
            raise HTTPException(status_code=422, detail="Unknown size.")
    glb = await read_upload(model, MAX_MODEL_MB, b"glTF", "garment model")
    picture = await read_upload(image, MAX_IMAGE_MB, IMAGE_MAGIC, "garment photo") if image else None

    garment_uuid = uuid.uuid4()
    folder = person_folder(person["uuid"]) / "prendas" / str(garment_uuid)
    try:
        db.execute(text("""
            INSERT INTO garment (person_id, name, garment_type_id, fit, size_id, model_status,
                                 front_crop_path, model_path, body_fingerprint, pipeline_info, uuid)
            VALUES (:p, :name, :type, :fit, :size, 'ready', :image, :model, :fp, :info, :uuid)
        """), {
            "p": person["id"], "name": name.strip(), "type": type_id, "fit": fit if fit in FITS else "regular",
            "size": size_id,
            "image": write(folder / "foto.jpg", picture) if picture else None,
            "model": write(folder / "modelo.glb", glb),
            "fp": hashlib.sha256(body_key.encode()).hexdigest(),
            "info": json.dumps({"body_key": body_key, "detail": detail[:200], "category": category[:40],
                                "sam3d_id": sam3d_id[:64]}),
            "uuid": garment_uuid.bytes,
        })
    except Exception:
        remove_folder(folder)
        raise
    return _out(_garment(db, person, str(garment_uuid)))


@router.delete("/{garment_id}", status_code=204)
def delete_garment(garment_id: str, person: CurrentPerson, db: DB) -> None:
    row = _garment(db, person, garment_id)
    db.execute(text("DELETE FROM garment WHERE id = :id"), {"id": row["id"]})
    remove_folder(person_folder(person["uuid"]) / "prendas" / row["uuid"])
