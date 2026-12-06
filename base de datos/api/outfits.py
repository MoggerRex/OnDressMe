"""Outfits guardados: un nombre, la captura del maniquí y las prendas del clóset que llevaba puestas.

Guarda referencias a las prendas (tabla outfit_garment), no copias: al ponerse el outfit la página
viste esas prendas, que ya tiene en el dispositivo. Si se borra una prenda, sale de sus outfits.
"""
import json
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection

from api.auth import CurrentPerson
from api.config import MAX_IMAGE_MB
from api.db import DB
from api.storage import absolute, person_folder, read_upload, remove_folder, write

router = APIRouter(prefix="/outfits", tags=["outfits"])
IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG", b"RIFF")  # JPEG, PNG, WebP
IMAGE_NAMES = {b"\xff\xd8\xff": "captura.jpg", b"\x89PNG": "captura.png", b"RIFF": "captura.webp"}
MAX_GARMENTS = 12

_SELECT = """
    SELECT o.id, BIN_TO_UUID(o.uuid) AS uuid, o.name, o.image_path, o.created_at
    FROM outfit o
    WHERE o.person_id = :p AND o.deleted_at IS NULL
"""


def _garment_ids(db: Connection, outfit_ids: list[int]) -> dict[int, list[str]]:
    if not outfit_ids:
        return {}
    rows = db.execute(text("""
        SELECT og.outfit_id, BIN_TO_UUID(g.uuid) AS uuid
        FROM outfit_garment og JOIN garment g ON g.id = og.garment_id
        WHERE og.outfit_id IN :ids AND g.deleted_at IS NULL
        ORDER BY og.layer
    """).bindparams(bindparam("ids", expanding=True)), {"ids": outfit_ids}).mappings().all()
    found: dict[int, list[str]] = {}
    for row in rows:
        found.setdefault(row["outfit_id"], []).append(row["uuid"])
    return found


def _out(row, garments: list[str]) -> dict:
    return {
        "id": row["uuid"],
        "name": row["name"],
        "garmentIds": garments,
        "hasImage": row["image_path"] is not None,
        "createdAt": row["created_at"].isoformat() + "Z",
    }


def _outfit(db: Connection, person: dict, outfit_id: str):
    try:
        key = uuid.UUID(outfit_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Outfit not found.") from error
    row = db.execute(text(_SELECT + " AND o.uuid = :u"), {"p": person["id"], "u": key}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Outfit not found.")
    return row


def _name(value: str) -> str:
    name = value.strip()
    if not name or len(name) > 80:
        raise HTTPException(status_code=422, detail="The outfit name must have 1 to 80 characters.")
    return name


@router.get("")
def list_outfits(person: CurrentPerson, db: DB) -> list[dict]:
    rows = db.execute(text(_SELECT + " ORDER BY o.created_at DESC"), {"p": person["id"]}).mappings().all()
    garments = _garment_ids(db, [row["id"] for row in rows])
    return [_out(row, garments.get(row["id"], [])) for row in rows]


@router.get("/{outfit_id}/image", response_class=FileResponse)
def get_image(outfit_id: str, person: CurrentPerson, db: DB) -> FileResponse:
    return FileResponse(absolute(_outfit(db, person, outfit_id)["image_path"]))


@router.post("", status_code=201)
async def create_outfit(
    person: CurrentPerson,
    db: DB,
    name: Annotated[str, Form()],
    garment_ids: Annotated[str, Form(description='JSON: ids de prendas del clóset, ["uuid", ...]')],
    image: Annotated[UploadFile | None, File()] = None,
) -> dict:
    title = _name(name)
    try:
        ids = json.loads(garment_ids)
        keys = list(dict.fromkeys(uuid.UUID(value).bytes for value in ids))
    except (ValueError, TypeError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid garment list.") from error
    if not keys or len(keys) > MAX_GARMENTS:
        raise HTTPException(status_code=422, detail="Put on at least one garment from your closet first.")
    rows = db.execute(text("""
        SELECT id, uuid FROM garment
        WHERE person_id = :p AND deleted_at IS NULL AND uuid IN :keys
    """).bindparams(bindparam("keys", expanding=True)), {"p": person["id"], "keys": keys}).mappings().all()
    by_key = {row["uuid"]: row["id"] for row in rows}
    if len(by_key) != len(keys):
        raise HTTPException(status_code=422, detail="Some of those garments are not in your closet.")
    picture = await read_upload(image, MAX_IMAGE_MB, IMAGE_MAGIC, "outfit picture") if image else None

    outfit_uuid = uuid.uuid4()
    folder = person_folder(person["uuid"]) / "outfits" / str(outfit_uuid)
    try:
        image_path = None
        if picture:
            filename = next(name for magic, name in IMAGE_NAMES.items() if picture.startswith(magic))
            image_path = write(folder / filename, picture)
        outfit_id = db.execute(text("""
            INSERT INTO outfit (person_id, name, image_path, uuid) VALUES (:p, :name, :image, :uuid)
        """), {"p": person["id"], "name": title, "image": image_path, "uuid": outfit_uuid.bytes}).lastrowid
        db.execute(text("INSERT INTO outfit_garment (outfit_id, garment_id, layer) VALUES (:o, :g, :layer)"),
                   [{"o": outfit_id, "g": by_key[key], "layer": layer} for layer, key in enumerate(keys)])
    except Exception:
        remove_folder(folder)
        raise
    row = _outfit(db, person, str(outfit_uuid))
    return _out(row, _garment_ids(db, [row["id"]]).get(row["id"], []))


class Rename(BaseModel):
    name: str


@router.patch("/{outfit_id}")
def rename_outfit(outfit_id: str, body: Rename, person: CurrentPerson, db: DB) -> dict:
    row = _outfit(db, person, outfit_id)
    db.execute(text("UPDATE outfit SET name = :n WHERE id = :id"), {"n": _name(body.name), "id": row["id"]})
    row = _outfit(db, person, outfit_id)
    return _out(row, _garment_ids(db, [row["id"]]).get(row["id"], []))


@router.delete("/{outfit_id}", status_code=204)
def delete_outfit(outfit_id: str, person: CurrentPerson, db: DB) -> None:
    row = _outfit(db, person, outfit_id)
    db.execute(text("DELETE FROM outfit WHERE id = :id"), {"id": row["id"]})  # sus prendas, en cascada
    remove_folder(person_folder(person["uuid"]) / "outfits" / row["uuid"])
