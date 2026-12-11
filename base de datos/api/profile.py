"""Personalización del perfil: foto, banner (imagen o color) y resultado de colorimetría.

Foto y banner usan las columnas photo_path / banner_path / banner_color_hex de person y store.
El resultado de colorimetría se guarda completo (paleta, maquillaje, razones...) como JSON junto
a los demás archivos de la persona.
"""
import json
import re
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import CurrentAccount, CurrentPerson
from api.config import STORAGE
from api.db import DB
from api.storage import absolute, person_folder, read_upload, write

router = APIRouter(prefix="/profile", tags=["perfil"])

MAX_MB = 15
EXTENSIONS = {b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png", b"RIFF": ".webp", b"GIF8": ".gif"}
COLUMN = {"photo": "photo_path", "banner": "banner_path"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class ColorIn(BaseModel):
    color: str | None = None


class ColorimetryIn(BaseModel):
    result: dict
    savedAt: str


def _owner(db: Connection, account_id: int) -> dict:
    """La fila de la persona o la tienda de la cuenta, con la carpeta de sus archivos."""
    for table in ("store", "person"):  # store primero: una tienda también tiene fila person (maniquí y clóset)
        row = db.execute(text(f"""
            SELECT BIN_TO_UUID(uuid) AS uuid, photo_path, banner_path, banner_color_hex
            FROM {table} WHERE account_id = :a
        """), {"a": account_id}).mappings().first()
        if row:
            base = person_folder(row["uuid"]) if table == "person" else STORAGE / "tiendas" / row["uuid"]
            return {**row, "table": table, "folder": base / "perfil"}
    raise HTTPException(status_code=403, detail="This account has no profile.")


def _version(relative: str | None) -> int | None:
    """Cambia cuando cambia el archivo, para que el navegador no muestre la imagen vieja."""
    if not relative or not (STORAGE / relative).is_file():
        return None
    return (STORAGE / relative).stat().st_mtime_ns // 1_000_000


def _forget(relative: str | None) -> None:
    if relative:
        (STORAGE / relative).unlink(missing_ok=True)


@router.get("")
def read(db: DB, account_id: CurrentAccount) -> dict:
    owner = _owner(db, account_id)
    saved = owner["folder"] / "colorimetria.json"
    return {
        "photo": _version(owner["photo_path"]),
        "banner": _version(owner["banner_path"]),
        "bannerColor": owner["banner_color_hex"],
        "colorimetry": json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else None,
    }


@router.put("/colorimetry", status_code=204)
def save_colorimetry(data: ColorimetryIn, db: DB, person: CurrentPerson) -> None:
    body = json.dumps(data.model_dump(), ensure_ascii=False).encode()
    if not isinstance(data.result.get("season"), str) or len(body) > 200_000:
        raise HTTPException(status_code=422, detail="That is not a valid color analysis result.")
    write(person_folder(person["uuid"]) / "perfil" / "colorimetria.json", body)


@router.put("/banner-color", status_code=204)
def save_banner_color(data: ColorIn, db: DB, account_id: CurrentAccount) -> None:
    if data.color is not None and not HEX.match(data.color):
        raise HTTPException(status_code=422, detail="Choose a valid color.")
    owner = _owner(db, account_id)
    if data.color is None:
        db.execute(text(f"UPDATE {owner['table']} SET banner_color_hex = NULL WHERE account_id = :a"),
                   {"a": account_id})
        return
    # La base solo admite banner de imagen o de color, no los dos.
    db.execute(text(f"UPDATE {owner['table']} SET banner_color_hex = :c, banner_path = NULL WHERE account_id = :a"),
               {"c": data.color, "a": account_id})
    _forget(owner["banner_path"])


@router.put("/{kind}")
async def save_image(kind: Literal["photo", "banner"], db: DB, account_id: CurrentAccount,
                     image: UploadFile = File(...)) -> dict:
    owner = _owner(db, account_id)
    data = await read_upload(image, MAX_MB, tuple(EXTENSIONS), "image")
    extension = next(ext for magic, ext in EXTENSIONS.items() if data.startswith(magic))
    path = write(owner["folder"] / f"{kind}{extension}", data)
    clear_color = ", banner_color_hex = NULL" if kind == "banner" else ""
    db.execute(text(f"UPDATE {owner['table']} SET {COLUMN[kind]} = :p{clear_color} WHERE account_id = :a"),
               {"p": path, "a": account_id})
    if owner[COLUMN[kind]] != path:
        _forget(owner[COLUMN[kind]])
    return {"version": _version(path)}


@router.get("/{kind}", response_class=FileResponse)
def image(kind: Literal["photo", "banner"], db: DB, account_id: CurrentAccount) -> FileResponse:
    return FileResponse(absolute(_owner(db, account_id)[COLUMN[kind]]))


@router.delete("/banner", status_code=204)
def delete_banner(db: DB, account_id: CurrentAccount) -> None:
    owner = _owner(db, account_id)
    db.execute(text(f"UPDATE {owner['table']} SET banner_path = NULL WHERE account_id = :a"), {"a": account_id})
    _forget(owner["banner_path"])
