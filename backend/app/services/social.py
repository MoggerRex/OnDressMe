"""Amistades y planes.

Reglas (docs/diccionario-datos.md, sección social):
- Una sola fila por pareja (índice único sobre LEAST/GREATEST de los dos ids).
- Pedir amistad a quien ya te la pidió la acepta. Pedirla de nuevo tras un rechazo vuelve la fila a `pending`.
- Quien envió una solicitud no se entera del rechazo: la sigue viendo como enviada.
- Los invitados a un plan deben ser amigos del anfitrión. Al terminar una amistad se quitan las invitaciones entre ambos.
"""

from datetime import timedelta

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database.models import Account, Friendship, Outfit, Person, Plan, PlanParticipant
from app.schemas.social import OutfitRef, ParticipantOut, PlanCreate, PlanOut
from app.services import profile
from app.services.auth import utcnow
from app.services.errors import ApiError


def _pair(a: int, b: int):
    return or_(
        and_(Friendship.requester_id == a, Friendship.addressee_id == b),
        and_(Friendship.requester_id == b, Friendship.addressee_id == a),
    )


def _friendship(db: Session, a: Person, b: Person) -> Friendship | None:
    return db.scalar(select(Friendship).where(_pair(a.id, b.id)).with_for_update())


def relation(db: Session, me: Person, other: Person) -> str:
    if me.id == other.id:
        return "self"
    row = db.scalar(select(Friendship).where(_pair(me.id, other.id)))
    if row is None:
        return "none"
    if row.status == "accepted":
        return "friends"
    if row.requester_id == me.id:
        return "request_sent"  # también si fue rechazada: quien la envió no se entera
    return "request_received" if row.status == "pending" else "none"


def are_friends(db: Session, a_id: int, b_id: int) -> bool:
    return db.scalar(select(Friendship.id).where(_pair(a_id, b_id), Friendship.status == "accepted")) is not None


def _active_people(db: Session, ids) -> list[Person]:
    return list(db.scalars(select(Person).join(Account).where(Person.id.in_(ids), Account.deleted_at.is_(None))))


def send_request(db: Session, me: Person, other: Person) -> str:
    if me.id == other.id:
        raise ApiError(422, "You cannot add yourself")
    row = _friendship(db, me, other)
    if row is None:
        db.add(Friendship(requester_id=me.id, addressee_id=other.id))
        try:
            db.flush()
        except IntegrityError as error:  # la otra persona la envió en el mismo instante
            raise ApiError(409, "There is already a request between you") from error
        return "request_sent"
    if row.status == "accepted":
        raise ApiError(409, "You are already friends")
    if row.status == "pending" and row.addressee_id == me.id:
        row.status, row.responded_at = "accepted", utcnow()  # los dos quieren: amistad
        return "friends"
    if row.status == "pending":
        raise ApiError(409, "Request already sent")
    # Rechazada: vuelve a pendiente, en la dirección de quien la pide ahora.
    row.requester_id, row.addressee_id, row.status, row.responded_at = me.id, other.id, "pending", None
    return "request_sent"


def respond(db: Session, me: Person, other: Person, accept: bool) -> None:
    row = _friendship(db, me, other)
    if row is None or row.status != "pending" or row.addressee_id != me.id:
        raise ApiError(404, "No pending request from that person")
    row.status, row.responded_at = ("accepted" if accept else "rejected"), utcnow()


def remove(db: Session, me: Person, other: Person) -> None:
    """Termina una amistad o cancela una solicitud enviada."""
    row = _friendship(db, me, other)
    if row is None or not (row.status == "accepted" or row.requester_id == me.id):
        raise ApiError(404, "You are not friends and have no request to cancel")
    db.delete(row)
    # Sin amistad no hay invitaciones: se quitan las de los planes de uno al otro.
    for host, guest in ((me, other), (other, me)):
        hosted = select(Plan.id).where(Plan.host_id == host.id)
        db.execute(delete(PlanParticipant).where(PlanParticipant.plan_id.in_(hosted), PlanParticipant.person_id == guest.id))


def friends(db: Session, me: Person) -> list[Person]:
    rows = db.scalars(select(Friendship).where(
        or_(Friendship.requester_id == me.id, Friendship.addressee_id == me.id), Friendship.status == "accepted"))
    ids = [r.addressee_id if r.requester_id == me.id else r.requester_id for r in rows]
    return sorted(_active_people(db, ids), key=lambda p: p.name.lower())


def requests(db: Session, me: Person) -> tuple[list[Person], list[Person]]:
    received = select(Friendship.requester_id).where(Friendship.addressee_id == me.id, Friendship.status == "pending")
    sent = select(Friendship.addressee_id).where(
        Friendship.requester_id == me.id, Friendship.status.in_(("pending", "rejected")))
    return _active_people(db, received), _active_people(db, sent)


# --- Planes -----------------------------------------------------------------------------------------


def _own_outfit(db: Session, me: Person, outfit_uuid) -> Outfit | None:
    if outfit_uuid is None:
        return None
    outfit = db.scalar(select(Outfit).where(
        Outfit.uuid == outfit_uuid, Outfit.person_id == me.id, Outfit.deleted_at.is_(None)))
    if outfit is None:
        raise ApiError(422, "Unknown outfit")
    return outfit


def _outfit_ref(plan: Plan, outfit: Outfit | None) -> OutfitRef | None:
    if outfit is None or outfit.deleted_at is not None:
        return None
    url = f"/api/plans/{plan.uuid}/outfits/{outfit.uuid}/image" if outfit.image_path else None
    return OutfitRef(uuid=outfit.uuid, name=outfit.name, image_url=url)


def plan_out(db: Session, me: Person, plan: Plan) -> PlanOut:
    people = {p.id: p for p in db.scalars(
        select(Person).where(Person.id.in_([plan.host_id] + [x.person_id for x in plan.participants])))}
    outfits = {o.id: o for o in db.scalars(select(Outfit).where(
        Outfit.id.in_([x.outfit_id for x in plan.participants if x.outfit_id])))}
    return PlanOut(
        uuid=plan.uuid, title=plan.title, starts_at=plan.starts_at, host=profile.card(people[plan.host_id]),
        is_host=plan.host_id == me.id, outfit=_outfit_ref(plan, plan.outfit),
        participants=[
            ParticipantOut(person=profile.card(people[x.person_id]), status=x.status,
                           outfit=_outfit_ref(plan, outfits.get(x.outfit_id)))
            for x in sorted(plan.participants, key=lambda x: people[x.person_id].name.lower())
        ],
        created_at=plan.created_at, updated_at=plan.updated_at,
    )


_PLAN_LOAD = (selectinload(Plan.participants), selectinload(Plan.outfit))


def get_plan(db: Session, me: Person, plan_uuid, host_only: bool = False) -> Plan:
    """Visible para el anfitrión y sus invitados; para los demás no existe (404)."""
    plan = db.scalar(select(Plan).options(*_PLAN_LOAD).where(Plan.uuid == plan_uuid, Plan.deleted_at.is_(None)))
    if plan is None or (plan.host_id != me.id and all(x.person_id != me.id for x in plan.participants)):
        raise ApiError(404, "Plan not found")
    if host_only and plan.host_id != me.id:
        raise ApiError(403, "Only the host can do this")
    return plan


def list_plans(db: Session, me: Person, include_past: bool) -> list[Plan]:
    mine = select(PlanParticipant.plan_id).where(PlanParticipant.person_id == me.id)
    statement = select(Plan).options(*_PLAN_LOAD).where(
        Plan.deleted_at.is_(None), or_(Plan.host_id == me.id, Plan.id.in_(mine)))
    if not include_past:
        statement = statement.where(Plan.starts_at >= utcnow() - timedelta(hours=12))
    return list(db.scalars(statement.order_by(Plan.starts_at)))


def invite(db: Session, me: Person, plan: Plan, usernames: list[str]) -> None:
    current = {x.person_id for x in plan.participants}
    for username in usernames:
        guest = profile.find_person(db, username)
        if guest.id == me.id:
            raise ApiError(422, "The host is not invited to their own plan")
        if not are_friends(db, me.id, guest.id):
            raise ApiError(422, f"@{username} is not your friend")
        if guest.id not in current:
            plan.participants.append(PlanParticipant(person_id=guest.id))
            current.add(guest.id)


def create_plan(db: Session, me: Person, data: PlanCreate) -> Plan:
    plan = Plan(host_id=me.id, title=data.title, starts_at=data.starts_at, outfit=_own_outfit(db, me, data.outfit))
    db.add(plan)
    invite(db, me, plan, data.invite)
    db.flush()
    return plan


def update_plan(db: Session, me: Person, plan: Plan, changes: dict) -> None:
    for field in ("title", "starts_at"):
        if field in changes:
            if changes[field] is None:
                raise ApiError(422, f"{field} cannot be empty")
            setattr(plan, field, changes[field])
    if "outfit" in changes:
        plan.outfit = _own_outfit(db, me, changes["outfit"])


def delete_plan(plan: Plan) -> None:
    plan.deleted_at = utcnow()


def remove_participant(db: Session, me: Person, plan: Plan, username: str) -> None:
    """El anfitrión quita a cualquiera; un invitado solo se quita a sí mismo (salir del plan)."""
    person = profile.find_person(db, username)
    if plan.host_id != me.id and person.id != me.id:
        raise ApiError(403, "Only the host can remove other people")
    row = next((x for x in plan.participants if x.person_id == person.id), None)
    if row is None:
        raise ApiError(404, "That person is not in this plan")
    plan.participants.remove(row)


def respond_plan(db: Session, me: Person, plan: Plan, status: str, outfit_uuid) -> None:
    row = next((x for x in plan.participants if x.person_id == me.id), None)
    if row is None:
        raise ApiError(403, "Only guests answer an invitation")
    row.status = status
    row.outfit_id = _own_outfit(db, me, outfit_uuid).id if (outfit_uuid and status == "accepted") else None


def plan_outfit_image(db: Session, me: Person, plan: Plan, outfit_uuid) -> str | None:
    """Captura de un outfit elegido para el plan: la ven todos los del plan, nadie más."""
    chosen = [plan.outfit_id] + [x.outfit_id for x in plan.participants if x.status == "accepted"]
    outfit = db.scalar(select(Outfit).where(
        Outfit.uuid == outfit_uuid, Outfit.id.in_([i for i in chosen if i]), Outfit.deleted_at.is_(None)))
    if outfit is None:
        raise ApiError(404, "Outfit not found in this plan")
    return outfit.image_path
