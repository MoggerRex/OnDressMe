"""Closet compartido ("jam"): una sala de hasta 4 personas que ven en vivo cómo se visten los demás.

Una jam vive solo en la memoria de la API: se crea cuando entra la primera persona y se borra cuando sale la
última (o cuando todas dejan de dar señales). No toca la base de datos más que para saber quién eres, si dos
personas son amigas y qué prendas/maniquí tienes. Cada cliente consulta GET /jam cada ~1.5 s (eso es también su
señal de vida); los modelos 3D de los demás se descargan por /jam/members/... solo entre miembros de la misma jam.
La voz va directo entre navegadores (WebRTC): la API solo les pasa los mensajes para conectarse (/jam/signal).
"""
import itertools
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Annotated, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from api.auth import current_person
from api.db import DB
from api.garments import PAGE_TYPES
from api.storage import absolute

router = APIRouter(prefix="/jam", tags=["closet compartido"])

MAX_MEMBERS = 4
MEMBER_TIMEOUT = 20.0  # sin consultar en tanto tiempo = se fue (cerró la pestaña, se cayó la red)
INVITE_TTL = 300.0
MAX_WORN = 12
MAX_MESSAGE = 300
MAX_HISTORY = 100  # mensajes que conserva cada jam
MAX_SDP = 20_000
MAX_SIGNALS = 20  # pendientes de recoger por persona


class JamError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


@dataclass
class Member:
    id: str
    name: str
    username: str | None
    worn: list[dict] = field(default_factory=list)  # [{id, type}] prendas del clóset que lleva puestas
    avatar_version: str | None = None
    seen: float = 0.0
    mic: bool = False  # tiene el micrófono encendido
    signals: list[dict] = field(default_factory=list)  # mensajes de conexión de voz que aún no recoge


@dataclass
class Jam:
    id: str
    members: dict[str, Member] = field(default_factory=dict)  # en orden de llegada
    messages: list[dict] = field(default_factory=list)  # el chat; se borra junto con la jam


class JamStore:
    """Estado de todas las jams. Seguro entre hilos (FastAPI corre las rutas síncronas en un grupo de hilos)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, max_members: int = MAX_MEMBERS):
        self._clock = clock
        self.max_members = max_members
        self._lock = threading.RLock()
        self.jams: dict[str, Jam] = {}
        self._of: dict[str, str] = {}  # persona -> jam
        self._invites: dict[tuple[str, str], dict] = {}  # (invitada, jam) -> {from, at}
        self._message_ids = itertools.count(1)
        self._signal_ids = itertools.count(1)

    # ---- internos (con el candado tomado)
    def _drop(self, person_id: str) -> None:
        jam_id = self._of.pop(person_id, None)
        jam = self.jams.get(jam_id) if jam_id else None
        if jam is None:
            return
        jam.members.pop(person_id, None)
        if not jam.members:  # sale el último: la jam se elimina junto con sus invitaciones
            del self.jams[jam.id]
            for key in [key for key in self._invites if key[1] == jam.id]:
                del self._invites[key]

    def _purge(self) -> None:
        now = self._clock()
        for jam in list(self.jams.values()):
            for member in list(jam.members.values()):
                if now - member.seen > MEMBER_TIMEOUT:
                    self._drop(member.id)
        for key, invite in list(self._invites.items()):
            if now - invite["at"] > INVITE_TTL or key[1] not in self.jams:
                del self._invites[key]

    def _add(self, jam: Jam, member: Member) -> None:
        member.seen = self._clock()
        jam.members[member.id] = member
        self._of[member.id] = jam.id
        self._invites.pop((member.id, jam.id), None)

    # ---- operaciones
    def enter(self, member: Member) -> str:
        """Crea una jam nueva con esta persona (o la devuelve si ya está en una)."""
        with self._lock:
            self._purge()
            if member.id in self._of:
                return self._of[member.id]
            jam = Jam(id=uuid.uuid4().hex[:12])
            self.jams[jam.id] = jam
            self._add(jam, member)
            return jam.id

    def accept(self, jam_id: str, member: Member) -> str:
        """Entra a una jam a la que te invitaron."""
        with self._lock:
            self._purge()
            jam = self.jams.get(jam_id)
            if self._of.get(member.id) == jam_id:
                return jam_id
            if jam is None or (member.id, jam_id) not in self._invites:
                raise JamError(404, "That invitation is no longer valid.")
            if len(jam.members) >= self.max_members:
                raise JamError(409, f"This jam is full ({self.max_members} people).")
            self._drop(member.id)  # si estabas en otra, sales de ella
            self._add(jam, member)
            return jam_id

    def leave(self, person_id: str) -> None:
        with self._lock:
            self._drop(person_id)

    def decline(self, jam_id: str, person_id: str) -> None:
        with self._lock:
            self._invites.pop((person_id, jam_id), None)

    def set_outfit(self, person_id: str, worn: list[dict], avatar_version: str | None) -> None:
        with self._lock:
            member = self._member(person_id)
            member.worn, member.avatar_version, member.seen = worn, avatar_version, self._clock()

    def invite(self, from_id: str, to_id: str) -> None:
        with self._lock:
            self._purge()
            jam = self.jams.get(self._of.get(from_id, ""))
            if jam is None:
                raise JamError(409, "Enter a jam before inviting people.")
            if to_id in jam.members:
                raise JamError(409, "That person is already in the jam.")
            if len(jam.members) >= self.max_members:
                raise JamError(409, f"This jam is full ({self.max_members} people).")
            self._invites[(to_id, jam.id)] = {"from": jam.members[from_id], "at": self._clock()}

    def send_message(self, person_id: str, message: str) -> None:
        message = message.strip()
        if not message or len(message) > MAX_MESSAGE:
            raise JamError(422, f"Write a message of up to {MAX_MESSAGE} characters.")
        with self._lock:
            self._purge()
            member = self._member(person_id)
            member.seen = self._clock()
            messages = self.jams[self._of[person_id]].messages
            messages.append({"id": next(self._message_ids), "from": member.id, "name": member.name,
                             "username": member.username, "text": message, "at": int(time.time() * 1000)})
            del messages[:-MAX_HISTORY]

    def set_mic(self, person_id: str, on: bool) -> None:
        with self._lock:
            self._member(person_id).mic = on

    def signal(self, from_id: str, to_id: str, kind: str, sdp: str) -> None:
        """Deja un mensaje de conexión de voz a otra persona de tu jam; lo recoge en su siguiente consulta."""
        with self._lock:
            self._purge()
            self._member(from_id)
            if to_id == from_id or not self.same_jam(from_id, to_id):
                raise JamError(403, "That person is not in your jam.")
            pending = self._member(to_id).signals
            pending.append({"id": next(self._signal_ids), "from": from_id, "type": kind, "sdp": sdp})
            del pending[:-MAX_SIGNALS]

    def _member(self, person_id: str) -> Member:
        jam = self.jams.get(self._of.get(person_id, ""))
        if jam is None:
            raise JamError(404, "You are not in a jam.")
        return jam.members[person_id]

    def same_jam(self, a: str, b: str) -> bool:
        with self._lock:
            return a in self._of and self._of.get(a) == self._of.get(b)

    def worn_ids(self, person_id: str) -> set[str]:
        with self._lock:
            return {item["id"] for item in self._member(person_id).worn}

    def state(self, person_id: str, after: int = 0, signal_after: int = 0) -> dict:
        """Lo que ve esta persona: su jam (si está en una) y sus invitaciones. Consultar cuenta como señal de vida.

        Del chat solo van los mensajes posteriores a `after` (el último que ya tiene), para no repetirlos cada vez."""
        with self._lock:
            member = None
            jam = self.jams.get(self._of.get(person_id, ""))
            if jam is not None:
                member = jam.members[person_id]
                member.seen = self._clock()
            self._purge()
            if member is not None:  # `signal_after`: hasta aquí ya los recibió, se pueden borrar
                member.signals = [s for s in member.signals if s["id"] > signal_after]
            invites = [
                {"jamId": jam_id, "from": {"id": inv["from"].id, "name": inv["from"].name,
                                           "username": inv["from"].username},
                 "members": len(self.jams[jam_id].members)}
                for (to_id, jam_id), inv in self._invites.items() if to_id == person_id
            ]
            if jam is None or person_id not in jam.members:
                return {"jam": None, "invites": invites, "maxMembers": self.max_members}
            invited = [to_id for (to_id, jam_id) in self._invites if jam_id == jam.id]
            return {
                "jam": {
                    "id": jam.id,
                    "members": [{
                        "id": m.id, "name": m.name, "username": m.username, "you": m.id == person_id,
                        "worn": m.worn, "avatarVersion": m.avatar_version, "mic": m.mic,
                    } for m in jam.members.values()],
                    "invited": invited,
                    "signals": list(member.signals),
                    "messages": [{**m, "you": m["from"] == person_id} for m in jam.messages if m["id"] > after],
                },
                "invites": invites,
                "maxMembers": self.max_members,
            }


store = JamStore()


# ---------- HTTP ----------
class OutfitIn(BaseModel):
    garment_ids: list[str] = []


def _canon(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Not found.") from error


def _uuid_bytes(value: str) -> bytes:
    return uuid.UUID(_canon(value)).bytes


def _member_of(db: Connection, person: dict) -> Member:
    row = db.execute(text("SELECT username, name FROM person WHERE id = :p"), {"p": person["id"]}).mappings().first()
    return Member(id=person["uuid"], name=row["name"], username=row["username"])


def _avatar_version(db: Connection, person_id: int) -> str | None:
    value = db.execute(text("SELECT updated_at FROM avatar WHERE person_id = :p AND status = 'ready'"),
                       {"p": person_id}).scalar()
    return value.isoformat() + "Z" if value else None


def are_friends(db: Connection, me: int, other: int) -> bool:
    return bool(db.execute(text("""
        SELECT 1 FROM friendship WHERE status = 'accepted'
          AND LEAST(requester_id, addressee_id) = LEAST(:a, :b) AND GREATEST(requester_id, addressee_id) = GREATEST(:a, :b)
    """), {"a": me, "b": other}).scalar())


def _call(action, *args):
    try:
        return action(*args)
    except JamError as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


Person = Annotated[dict, Depends(current_person)]


@router.get("")
def get_jam(person: Person, after: int = 0, signal_after: int = 0) -> dict:
    return store.state(person["uuid"], after, signal_after)


@router.post("", status_code=201)
def enter_jam(person: Person, db: DB) -> dict:
    """Entra a tu jam: si no estás en ninguna, se crea una nueva contigo adentro."""
    store.enter(_member_of(db, person))
    _publish_outfit(db, person, [])
    return store.state(person["uuid"])


@router.post("/{jam_id}/join")
def join_jam(jam_id: str, person: Person, db: DB) -> dict:
    _call(store.accept, jam_id, _member_of(db, person))
    _publish_outfit(db, person, [])
    return store.state(person["uuid"])


@router.post("/{jam_id}/decline", status_code=204)
def decline_invite(jam_id: str, person: Person) -> None:
    store.decline(jam_id, person["uuid"])


@router.delete("", status_code=204)
def leave_jam(person: Person) -> None:
    store.leave(person["uuid"])


def _publish_outfit(db: Connection, person: dict, garment_ids: list[str]) -> None:
    worn = []
    for garment_id in garment_ids[:MAX_WORN]:
        row = db.execute(text("""
            SELECT gt.code FROM garment g JOIN garment_type gt ON gt.id = g.garment_type_id
            WHERE g.person_id = :p AND g.uuid = :u AND g.deleted_at IS NULL AND g.model_status = 'ready'
        """), {"p": person["id"], "u": _uuid_bytes(garment_id)}).scalar()
        if row is not None:
            worn.append({"id": _canon(garment_id), "type": PAGE_TYPES.get(row, row)})
    _call(store.set_outfit, person["uuid"], worn, _avatar_version(db, person["id"]))


@router.put("/outfit", status_code=204)
def set_outfit(body: OutfitIn, person: Person, db: DB) -> None:
    """Tu outfit actual (ids de prendas de tu clóset) para que los demás lo vean."""
    _publish_outfit(db, person, body.garment_ids)


class MessageIn(BaseModel):
    text: str = Field(max_length=MAX_MESSAGE)


@router.post("/chat", status_code=204)
def send_message(body: MessageIn, person: Person) -> None:
    """Manda un mensaje al chat de tu jam."""
    _call(store.send_message, person["uuid"], body.text)


class MicIn(BaseModel):
    on: bool


class SignalIn(BaseModel):
    type: Literal["offer", "answer"]
    sdp: str = Field(min_length=1, max_length=MAX_SDP)


@router.put("/mic", status_code=204)
def set_mic(body: MicIn, person: Person) -> None:
    """Avisa a los demás si tienes el micrófono encendido."""
    _call(store.set_mic, person["uuid"], body.on)


@router.post("/signal/{person_id}", status_code=204)
def send_signal(person_id: str, body: SignalIn, person: Person) -> None:
    _call(store.signal, person["uuid"], _canon(person_id), body.type, body.sdp)


@router.post("/invite/{person_id}", status_code=204)
def invite(person_id: str, person: Person, db: DB) -> None:
    target = _canon(person_id)
    other = db.execute(text("""
        SELECT p.id FROM person p JOIN account a ON a.id = p.account_id AND a.deleted_at IS NULL WHERE p.uuid = :u
    """), {"u": _uuid_bytes(target)}).scalar()
    if other is None or not are_friends(db, person["id"], other):
        raise HTTPException(status_code=403, detail="You can only invite your connections.")
    _call(store.invite, person["uuid"], target)


def _owner(db: Connection, person: dict, owner_id: str) -> int:
    """El dueño de lo que se pide, solo si comparte jam contigo."""
    if not store.same_jam(person["uuid"], _canon(owner_id)):
        raise HTTPException(status_code=403, detail="That person is not in your jam.")
    return db.execute(text("SELECT id FROM person WHERE uuid = :u"), {"u": _uuid_bytes(owner_id)}).scalar()


# El navegador guarda el modelo y solo lo revalida (ETag): al volver a una jam no se descarga otra vez si no cambió.
_REVALIDATE = {"Cache-Control": "private, no-cache"}


@router.get("/members/{owner_id}/avatar", response_class=FileResponse)
def member_avatar(owner_id: str, person: Person, db: DB) -> FileResponse:
    owner = _owner(db, person, owner_id)
    path = db.execute(text("SELECT model_path FROM avatar WHERE person_id = :p AND status = 'ready'"),
                      {"p": owner}).scalar()
    return FileResponse(absolute(path), media_type="model/gltf-binary", headers=_REVALIDATE)


@router.get("/members/{owner_id}/garments/{garment_id}", response_class=FileResponse)
def member_garment(owner_id: str, garment_id: str, person: Person, db: DB) -> FileResponse:
    if not store.same_jam(person["uuid"], _canon(owner_id)):
        raise HTTPException(status_code=403, detail="That person is not in your jam.")
    if _canon(garment_id) not in store.worn_ids(_canon(owner_id)):
        raise HTTPException(status_code=403, detail="That garment is not part of their outfit.")
    path = db.execute(text("""
        SELECT g.model_path FROM garment g JOIN person p ON p.id = g.person_id
        WHERE p.uuid = :o AND g.uuid = :u AND g.deleted_at IS NULL AND g.model_status = 'ready'
    """), {"o": _uuid_bytes(owner_id), "u": _uuid_bytes(garment_id)}).scalar()
    return FileResponse(absolute(path), media_type="model/gltf-binary", headers=_REVALIDATE)
