"""El maniquí SAM 3D de cada persona: su GLB, el cuerpo predicho (NPZ) y sus medidas.

Con el NPZ el servidor 3D reconstruye el mismo cuerpo en cualquier computadora, así la ropa
hecha para él le sigue quedando.
"""
import hashlib
import json
import re
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import CurrentPerson
from api.config import MAX_MODEL_MB
from api.db import DB
from api.storage import absolute, person_folder, read_upload, remove_folder, write

router = APIRouter(prefix="/avatar", tags=["maniquí"])
BASE_KEY = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
# Columnas *_factor del esquema y sus límites (CHECK de la tabla avatar).
FACTORS = {"chest": (0.85, 1.4), "waist": (0.8, 1.35), "hips": (0.85, 1.4), "arms": (0.8, 1.7), "legs": (0.8, 1.5)}
SOURCES = {"photo", "manual", "no_segmentation", "error"}


def _row(db: Connection, person_id: int):
    return db.execute(text("""
        SELECT BIN_TO_UUID(uuid) AS id, model_path, base_path, base_key, shape, shape_source, updated_at
        FROM avatar WHERE person_id = :p AND status = 'ready'
    """), {"p": person_id}).mappings().first()


def _out(row) -> dict:
    return {
        "id": row["id"],
        "baseKey": row["base_key"],
        "shape": json.loads(row["shape"]) if row["shape"] else {},
        "source": row["shape_source"],
        # Versión del maniquí: si cambia, los otros dispositivos lo vuelven a descargar.
        "version": row["updated_at"].isoformat() + "Z",
    }


def delete_other_bodies(db: Connection, person: dict, base_key: str | None) -> None:
    """Borra la ropa cosida para otro cuerpo (otra foto): ya no le queda al maniquí nuevo."""
    rows = db.execute(text("""
        SELECT id, BIN_TO_UUID(uuid) AS uuid FROM garment
        WHERE person_id = :p AND (:base IS NULL OR
              COALESCE(JSON_UNQUOTE(JSON_EXTRACT(pipeline_info, '$.body_key')), '') NOT LIKE CONCAT(:base, '|%'))
    """), {"p": person["id"], "base": base_key}).mappings().all()
    for row in rows:
        db.execute(text("DELETE FROM garment WHERE id = :id"), {"id": row["id"]})
        remove_folder(person_folder(person["uuid"]) / "prendas" / row["uuid"])


@router.get("")
def get_avatar(person: CurrentPerson, db: DB) -> dict:
    row = _row(db, person["id"])
    if row is None:
        raise HTTPException(status_code=404, detail="No mannequin saved yet.")
    return _out(row)


@router.get("/model", response_class=FileResponse)
def get_model(person: CurrentPerson, db: DB) -> FileResponse:
    row = _row(db, person["id"])
    return FileResponse(absolute(row["model_path"] if row else None), media_type="model/gltf-binary")


@router.get("/state", response_class=FileResponse)
def get_state(person: CurrentPerson, db: DB) -> FileResponse:
    row = _row(db, person["id"])
    return FileResponse(absolute(row["base_path"] if row else None), media_type="application/octet-stream")


@router.put("")
async def save_avatar(
    person: CurrentPerson,
    db: DB,
    model: Annotated[UploadFile, File()],
    state: Annotated[UploadFile, File()],
    shape: Annotated[str, Form()],
    base_key: Annotated[str, Form()],
    body_key: Annotated[str, Form()],
    source: Annotated[str, Form()] = "",
) -> dict:
    if not BASE_KEY.match(base_key) or not body_key.startswith(f"{base_key}|"):
        raise HTTPException(status_code=422, detail="Invalid mannequin key.")
    try:
        measures = json.loads(shape)
        if not isinstance(measures, dict) or not all(isinstance(v, (int, float)) for v in measures.values()):
            raise ValueError
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Invalid mannequin measurements.") from error
    glb = await read_upload(model, MAX_MODEL_MB, b"glTF", "mannequin model")
    npz = await read_upload(state, MAX_MODEL_MB, b"PK", "mannequin body")

    previous = _row(db, person["id"])
    if previous is None or previous["base_key"] != base_key:
        delete_other_bodies(db, person, base_key)
    folder = person_folder(person["uuid"]) / "avatar"
    factors = {name: min(max(float(measures.get(name, 1.0)), low), high) for name, (low, high) in FACTORS.items()}
    db.execute(text("""
        INSERT INTO avatar (person_id, model_path, base_path, base_key, body_fingerprint, status, shape_source,
                            chest_factor, waist_factor, hips_factor, arms_factor, legs_factor, bust_cm, shape, uuid)
        VALUES (:p, :model, :base, :key, :fp, 'ready', :source,
                :chest, :waist, :hips, :arms, :legs, :bust, :shape, :uuid)
        ON DUPLICATE KEY UPDATE model_path = VALUES(model_path), base_path = VALUES(base_path),
            base_key = VALUES(base_key), body_fingerprint = VALUES(body_fingerprint), status = 'ready',
            shape_source = VALUES(shape_source), chest_factor = VALUES(chest_factor),
            waist_factor = VALUES(waist_factor), hips_factor = VALUES(hips_factor),
            arms_factor = VALUES(arms_factor), legs_factor = VALUES(legs_factor), bust_cm = VALUES(bust_cm),
            shape = VALUES(shape), updated_at = CURRENT_TIMESTAMP(6)
    """), {
        "p": person["id"],
        "model": write(folder / "modelo.glb", glb),
        "base": write(folder / "cuerpo.npz", npz),
        "key": base_key,
        "fp": hashlib.sha256(body_key.encode()).hexdigest(),
        "source": source if source in SOURCES else None,
        **factors,
        "bust": min(max(float(measures.get("bust", 0.0)), 0.0), 11.0),
        "shape": json.dumps(measures),
        "uuid": uuid.uuid4().bytes,
    })
    return _out(_row(db, person["id"]))


@router.delete("", status_code=204)
def delete_avatar(person: CurrentPerson, db: DB) -> None:
    """Borra el maniquí y toda su ropa (botón "Borrado temporal")."""
    delete_other_bodies(db, person, None)
    db.execute(text("DELETE FROM avatar WHERE person_id = :p"), {"p": person["id"]})
    remove_folder(person_folder(person["uuid"]))
