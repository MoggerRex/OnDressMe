"""Marketplace: cada persona publica una prenda de su clóset y los demás la ven y contactan al vendedor.

Usa la tabla `listing` del esquema. El estado que ve la persona se guarda con los valores del esquema:
    available (Disponible) = published   |   paused (En pausa) = withdrawn   |   sold (Vendido) = sold
Solo las publicaciones "available" salen en el marketplace público; las otras dos solo las ve su dueño en
"Mis artículos". La foto de la publicación es la de la prenda, copiada al publicar (así los demás la ven sin
tener acceso al clóset del vendedor y sigue ahí aunque la prenda se borre).
"""
import uuid
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import CurrentAccount, CurrentPerson
from api.config import STORAGE
from api.db import DB
from api.storage import absolute, person_folder, remove_folder, write

router = APIRouter(prefix="/marketplace", tags=["marketplace"])

STATUS_TO_DB = {"available": "published", "paused": "withdrawn", "sold": "sold"}
STATUS_FROM_DB = {value: key for key, value in STATUS_TO_DB.items()}
CONDITIONS = {"new_with_tags", "like_new", "very_good", "good", "fair"}
CATEGORY_OF = {  # garment_type.code -> categoría que ve la persona
    "tshirt": "Tops", "tank_top": "Tops", "long_sleeve": "Tops", "pants": "Bottoms", "shorts": "Bottoms",
    "skirt": "Bottoms", "jacket": "Outerwear", "blazer": "Outerwear", "shoes": "Shoes",
}
MAX_PRICE = Decimal("99999999.99")

_SELECT = """
    SELECT BIN_TO_UUID(l.uuid) AS id, l.title, l.description, l.item_condition, l.price, l.currency, l.status,
           l.created_at, l.updated_at, gt.code AS type_code, sz.code AS size,
           (SELECT COUNT(*) FROM listing_photo lp WHERE lp.listing_id = l.id) AS photos,
           l.shows_phone, l.shows_email, a.phone, a.email,
           BIN_TO_UUID(p.uuid) AS seller_id, IF(s.id IS NULL, p.username, NULL) AS username,
           COALESCE(s.name, p.name) AS seller_name, s.id IS NOT NULL AS is_store
    FROM listing l
    JOIN garment_type gt ON gt.id = l.garment_type_id
    JOIN size sz ON sz.id = l.size_id
    JOIN account a ON a.id = l.account_id AND a.deleted_at IS NULL
    JOIN person p ON p.account_id = a.id
    LEFT JOIN store s ON s.account_id = a.id
    WHERE l.deleted_at IS NULL
"""


class NewListing(BaseModel):
    garment_id: str
    title: str
    price: str
    size: str
    condition: str
    description: str


class NewStatus(BaseModel):
    status: str


def parse_price(value: str) -> Decimal:
    """Precio con hasta 2 decimales, mayor que 0 (el esquema lo exige)."""
    try:
        price = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise HTTPException(status_code=422, detail="Enter a valid price.") from error
    if not price.is_finite() or price <= 0 or price > MAX_PRICE or price != price.quantize(Decimal("0.01")):
        raise HTTPException(status_code=422, detail="Enter a valid price greater than 0, with up to 2 decimals.")
    return price


def _out(row, mine: bool) -> dict:
    out = {
        "id": row["id"],
        "name": row["title"],
        "description": row["description"],
        "category": CATEGORY_OF.get(row["type_code"], "Tops"),
        "size": row["size"],
        "condition": row["item_condition"],
        "price": float(row["price"]),
        "currency": row["currency"],
        "status": STATUS_FROM_DB[row["status"]],
        "hasPhoto": row["photos"] > 0,
        "createdAt": row["created_at"].isoformat() + "Z",
        "updatedAt": row["updated_at"].isoformat() + "Z",
        "seller": {"id": row["seller_id"], "name": row["seller_name"], "username": row["username"],
                   "isStore": bool(row["is_store"]),
                   "phone": row["phone"] if row["shows_phone"] else None,
                   "email": row["email"] if row["shows_email"] else None},
    }
    out["mine"] = mine
    return out


def _listing_pk(db: Connection, listing_id: str, account_id: int) -> tuple[int, bool]:
    """Fila de una publicación que esta cuenta puede ver (suya, o disponible de otra). Devuelve (id, es_mía)."""
    try:
        key = uuid.UUID(listing_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Listing not found.") from error
    row = db.execute(text("SELECT id, account_id, status FROM listing WHERE uuid = :u AND deleted_at IS NULL"),
                     {"u": key}).mappings().first()
    if row is None or (row["account_id"] != account_id and row["status"] != "published"):
        raise HTTPException(status_code=404, detail="Listing not found.")
    return row["id"], row["account_id"] == account_id


@router.get("")
def public_listings(db: DB, account_id: CurrentAccount, q: str = "") -> list[dict]:
    """Todo lo que está Disponible (de cualquier persona), lo más nuevo primero."""
    sql = _SELECT + " AND l.status = 'published'"
    params: dict = {}
    query = q.strip()
    if query:
        sql += " AND (l.title LIKE :q OR COALESCE(s.name, p.name) LIKE :q)"
        params["q"] = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    rows = db.execute(text(sql + " ORDER BY l.created_at DESC LIMIT 200"), params).mappings().all()
    own = db.execute(text("SELECT BIN_TO_UUID(uuid) FROM person WHERE account_id = :a"), {"a": account_id}).scalar()
    return [_out(r, r["seller_id"] == own) for r in rows]


@router.get("/mine")
def my_listings(db: DB, person: CurrentPerson, account_id: CurrentAccount) -> list[dict]:
    """"Mis artículos": todas mis publicaciones, en cualquier estado."""
    rows = db.execute(text(_SELECT + " AND l.account_id = :a ORDER BY l.created_at DESC"),
                      {"a": account_id}).mappings().all()
    return [_out(r, True) for r in rows]


@router.post("", status_code=201)
def publish(data: NewListing, db: DB, person: CurrentPerson, account_id: CurrentAccount) -> dict:
    title, description = data.title.strip(), data.description.strip()
    if not title or len(title) > 80:
        raise HTTPException(status_code=422, detail="Add an item name of up to 80 characters.")
    if not description or len(description) > 1000:
        raise HTTPException(status_code=422, detail="Add a description of up to 1000 characters.")
    if data.condition not in CONDITIONS:
        raise HTTPException(status_code=422, detail="Choose a condition.")
    price = parse_price(data.price)
    try:
        garment_key = uuid.UUID(data.garment_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Garment not found.") from error
    garment = db.execute(text("""
        SELECT g.id, g.garment_type_id, gt.code AS type_code, g.front_crop_path
        FROM garment g JOIN garment_type gt ON gt.id = g.garment_type_id
        WHERE g.uuid = :u AND g.person_id = :p AND g.deleted_at IS NULL AND g.model_status = 'ready'
        FOR UPDATE
    """), {"u": garment_key, "p": person["id"]}).mappings().first()
    if garment is None:
        raise HTTPException(status_code=404, detail="Choose one of the garments in your closet.")
    if db.execute(text("SELECT 1 FROM listing WHERE garment_id = :g AND status IN ('published', 'withdrawn') "
                       "AND deleted_at IS NULL LIMIT 1"), {"g": garment["id"]}).scalar():
        raise HTTPException(status_code=409, detail="This garment is already listed. Manage it in My items.")
    kind = "shoes" if garment["type_code"] == "shoes" else "clothing"
    size_id = db.execute(text("SELECT id FROM size WHERE kind = :k AND code = :c"),
                         {"k": kind, "c": data.size.strip()}).scalar()
    if size_id is None:
        raise HTTPException(status_code=422, detail="Choose a size.")
    phone = db.execute(text("SELECT phone FROM account WHERE id = :a"), {"a": account_id}).scalar()

    listing_uuid = uuid.uuid4()
    folder = person_folder(person["uuid"]) / "marketplace" / str(listing_uuid)
    try:
        listing_id = db.execute(text("""
            INSERT INTO listing (account_id, garment_id, title, description, garment_type_id, size_id,
                                 item_condition, price, status, shows_phone, shows_email, uuid)
            VALUES (:a, :g, :title, :descr, :type, :size, :cond, :price, 'published', :phone, TRUE, :uuid)
        """), {"a": account_id, "g": garment["id"], "title": title, "descr": description,
               "type": garment["garment_type_id"], "size": size_id, "cond": data.condition, "price": price,
               "phone": bool(phone), "uuid": listing_uuid.bytes}).lastrowid
        if garment["front_crop_path"]:  # se copia la foto de la prenda: la publicación no depende de ella después
            copy = write(folder / "foto.jpg", absolute(garment["front_crop_path"]).read_bytes())
            db.execute(text("INSERT INTO listing_photo (listing_id, photo_path, sort_order) VALUES (:l, :p, 0)"),
                       {"l": listing_id, "p": copy})
    except Exception:
        remove_folder(folder)
        raise
    return _find(db, str(listing_uuid), account_id)


def _find(db: Connection, listing_id: str, account_id: int) -> dict:
    row = db.execute(text(_SELECT + " AND l.uuid = :u"), {"u": uuid.UUID(listing_id).bytes}).mappings().one()
    own = db.execute(text("SELECT id FROM listing WHERE uuid = :u AND account_id = :a"),
                     {"u": uuid.UUID(listing_id).bytes, "a": account_id}).scalar() is not None
    return _out(row, own)


@router.patch("/{listing_id}/status")
def set_status(listing_id: str, data: NewStatus, db: DB, person: CurrentPerson, account_id: CurrentAccount) -> dict:
    """Disponible / En pausa / Vendido. Solo el dueño; "Vendido" saca la publicación del marketplace."""
    if data.status not in STATUS_TO_DB:
        raise HTTPException(status_code=422, detail="Status must be available, paused or sold.")
    pk, mine = _listing_pk(db, listing_id, account_id)
    if not mine:
        raise HTTPException(status_code=403, detail="Only the seller can change this listing.")
    db.execute(text("UPDATE listing SET status = :s WHERE id = :id"), {"s": STATUS_TO_DB[data.status], "id": pk})
    return _find(db, listing_id, account_id)


@router.get("/{listing_id}/photo", response_class=FileResponse)
def photo(listing_id: str, db: DB, account_id: CurrentAccount) -> FileResponse:
    pk, _ = _listing_pk(db, listing_id, account_id)
    path = db.execute(text("SELECT photo_path FROM listing_photo WHERE listing_id = :l ORDER BY sort_order LIMIT 1"),
                      {"l": pk}).scalar()
    return FileResponse(absolute(path))


@router.delete("/{listing_id}", status_code=204)
def delete_listing(listing_id: str, db: DB, person: CurrentPerson, account_id: CurrentAccount) -> None:
    """Quita la publicación para siempre (si te arrepentiste). Solo el dueño; la prenda del armario no se toca."""
    pk, mine = _listing_pk(db, listing_id, account_id)
    if not mine:
        raise HTTPException(status_code=403, detail="Only the seller can delete this listing.")
    db.execute(text("UPDATE listing SET deleted_at = UTC_TIMESTAMP(6) WHERE id = :id"), {"id": pk})
    remove_folder(person_folder(person["uuid"]) / "marketplace" / listing_id)


def _store(db: Connection, seller_id: str):
    """La tienda detrás de un vendedor del marketplace (seller.id). 404 si no es una tienda."""
    try:
        key = uuid.UUID(seller_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Store not found.") from error
    row = db.execute(text("""
        SELECT s.account_id, s.name, s.banner_path, s.banner_color_hex
        FROM person p
        JOIN account a ON a.id = p.account_id AND a.deleted_at IS NULL
        JOIN store s ON s.account_id = a.id
        WHERE p.uuid = :u
    """), {"u": key}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Store not found.")
    return row


@router.get("/stores/{seller_id}")
def store_page(seller_id: str, db: DB, account_id: CurrentAccount) -> dict:
    """Lo que cualquiera ve arriba del perfil de una tienda: su nombre y su banner (imagen o color)."""
    store = _store(db, seller_id)
    path = store["banner_path"]
    file = STORAGE / path if path else None
    return {
        "name": store["name"],
        "bannerColor": store["banner_color_hex"],
        # Cambia con el archivo, para que el navegador no muestre el banner viejo.
        "bannerVersion": file.stat().st_mtime_ns // 1_000_000 if file and file.is_file() else None,
        "mine": store["account_id"] == account_id,
    }


@router.get("/stores/{seller_id}/banner", response_class=FileResponse)
def store_banner(seller_id: str, db: DB, account_id: CurrentAccount) -> FileResponse:
    return FileResponse(absolute(_store(db, seller_id)["banner_path"]))


@router.get("/sellers/{seller_id}/photo", response_class=FileResponse)
def seller_photo(seller_id: str, db: DB, account_id: CurrentAccount) -> FileResponse:
    """Foto de perfil de quien vende, solo mientras tenga algo Disponible (o si es la tuya)."""
    try:
        key = uuid.UUID(seller_id).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Seller not found.") from error
    path = db.execute(text("""
        SELECT IF(s.id IS NULL, p.photo_path, s.photo_path)
        FROM person p
        JOIN account a ON a.id = p.account_id AND a.deleted_at IS NULL
        LEFT JOIN store s ON s.account_id = a.id
        WHERE p.uuid = :u AND (a.id = :a OR EXISTS (
            SELECT 1 FROM listing l WHERE l.account_id = a.id AND l.status = 'published' AND l.deleted_at IS NULL))
    """), {"u": key, "a": account_id}).scalar()
    return FileResponse(absolute(path))
