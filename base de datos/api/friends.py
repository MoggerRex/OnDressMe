"""Conexiones (amigos) entre personas: buscar, pedir, aceptar o rechazar, y la lista de amigos.

Usa la tabla friendship: una sola fila por pareja, en cualquier dirección. Las solicitudes pendientes
que recibió alguien son sus notificaciones (la página las consulta cada pocos segundos).
"""
import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import CurrentPerson
from api.db import DB

router = APIRouter(prefix="/friends", tags=["conexiones"])

# La otra persona de cada amistad en la que participa :me, con su estado visto desde :me.
_PAIRS = """
    SELECT BIN_TO_UUID(o.uuid) AS id, o.username, o.name, f.status, f.created_at, f.responded_at,
           (f.requester_id = :me) AS sent
    FROM friendship f
    JOIN person o ON o.id = IF(f.requester_id = :me, f.addressee_id, f.requester_id)
    JOIN account a ON a.id = o.account_id AND a.deleted_at IS NULL
    WHERE :me IN (f.requester_id, f.addressee_id)
"""


def _iso(value) -> str | None:
    return value.isoformat() + "Z" if value else None


def _person(row) -> dict:
    return {"id": row["id"], "username": row["username"], "name": row["name"]}


def _relation(row) -> str:
    """none | sent (la pedí yo) | received (me la pidieron) | friends."""
    if row is None or row["status"] == "rejected":
        return "none"
    if row["status"] == "accepted":
        return "friends"
    return "sent" if row["sent"] else "received"


def _other(db: Connection, person_uuid: str) -> int:
    try:
        key = uuid.UUID(person_uuid).bytes
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Person not found.") from error
    other = db.execute(text("""
        SELECT p.id FROM person p JOIN account a ON a.id = p.account_id AND a.deleted_at IS NULL
        WHERE p.uuid = :u AND a.type = 'personal'
    """), {"u": key}).scalar()
    if other is None:
        raise HTTPException(status_code=404, detail="Person not found.")
    return other


def _pair(db: Connection, me: int, other: int):
    return db.execute(text("""
        SELECT id, requester_id, status FROM friendship
        WHERE LEAST(requester_id, addressee_id) = LEAST(:a, :b)
          AND GREATEST(requester_id, addressee_id) = GREATEST(:a, :b)
        FOR UPDATE
    """), {"a": me, "b": other}).mappings().first()


@router.get("")
def overview(db: DB, person: CurrentPerson) -> dict:
    """Amigos, solicitudes recibidas (notificaciones) y enviadas."""
    rows = db.execute(text(_PAIRS + " ORDER BY COALESCE(f.responded_at, f.created_at) DESC"),
                      {"me": person["id"]}).mappings().all()
    return {
        "friends": [{**_person(r), "since": _iso(r["responded_at"])} for r in rows if r["status"] == "accepted"],
        "incoming": [{**_person(r), "requestedAt": _iso(r["created_at"])}
                     for r in rows if r["status"] == "pending" and not r["sent"]],
        "outgoing": [{**_person(r), "requestedAt": _iso(r["created_at"])}
                     for r in rows if r["status"] == "pending" and r["sent"]],
    }


@router.get("/search")
def search(q: str, db: DB, person: CurrentPerson) -> list[dict]:
    """Personas por username o nombre (sin contarte a ti), con cómo te relacionas con cada una."""
    query = q.strip().lstrip("@")
    if len(query) < 2:
        return []
    like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    people = db.execute(text("""
        SELECT BIN_TO_UUID(p.uuid) AS id, p.id AS pk, p.username, p.name
        FROM person p JOIN account a ON a.id = p.account_id AND a.deleted_at IS NULL AND a.type = 'personal'
        WHERE p.id <> :me AND (p.username LIKE :q OR p.name LIKE :q)
        ORDER BY (p.username = :exact) DESC, (p.username LIKE :start) DESC, p.username
        LIMIT 20
    """), {"me": person["id"], "q": like, "exact": query, "start": query + "%"}).mappings().all()
    relations = {r["id"]: r for r in db.execute(text(_PAIRS), {"me": person["id"]}).mappings().all()}
    return [{**_person(p), "relation": _relation(relations.get(p["id"]))} for p in people]


@router.post("/{person_id}", status_code=201)
def request_connection(person_id: str, db: DB, person: CurrentPerson) -> dict:
    """Pide la conexión. Si esa persona ya te la había pedido, quedan conectados."""
    me, other = person["id"], _other(db, person_id)
    if other == me:
        raise HTTPException(status_code=400, detail="You cannot connect with yourself.")
    pair = _pair(db, me, other)
    if pair is None:
        db.execute(text("INSERT INTO friendship (requester_id, addressee_id) VALUES (:me, :o)"), {"me": me, "o": other})
        return {"relation": "sent"}
    if pair["status"] == "accepted":
        return {"relation": "friends"}
    if pair["status"] == "pending" and pair["requester_id"] != me:
        return accept(person_id, db, person)
    # Pendiente mía, o rechazada antes: se pide de nuevo, ahora de mí a esa persona.
    db.execute(text("""
        UPDATE friendship SET requester_id = :me, addressee_id = :o, status = 'pending',
                              responded_at = NULL, created_at = CURRENT_TIMESTAMP(6)
        WHERE id = :id
    """), {"me": me, "o": other, "id": pair["id"]})
    return {"relation": "sent"}


def _answer(db: Connection, person: dict, person_id: str, status: str) -> None:
    other = _other(db, person_id)
    pair = _pair(db, person["id"], other)
    if pair is None or pair["status"] != "pending" or pair["requester_id"] != other:
        raise HTTPException(status_code=404, detail="That connection request no longer exists.")
    db.execute(text("UPDATE friendship SET status = :s, responded_at = UTC_TIMESTAMP(6) WHERE id = :id"),
               {"s": status, "id": pair["id"]})


@router.post("/{person_id}/accept")
def accept(person_id: str, db: DB, person: CurrentPerson) -> dict:
    _answer(db, person, person_id, "accepted")
    return {"relation": "friends"}


@router.post("/{person_id}/decline")
def decline(person_id: str, db: DB, person: CurrentPerson) -> dict:
    _answer(db, person, person_id, "rejected")
    return {"relation": "none"}


@router.delete("/{person_id}", status_code=204)
def remove(person_id: str, db: DB, person: CurrentPerson) -> None:
    """Quita la conexión, o cancela la solicitud que enviaste."""
    pair = _pair(db, person["id"], _other(db, person_id))
    if pair is not None:
        db.execute(text("DELETE FROM friendship WHERE id = :id"), {"id": pair["id"]})
