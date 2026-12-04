"""Amistades y planes (solo cuentas personales). Ver docs/api.md."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse

from app.api import files
from app.api.auth import DbSession, current_person
from app.database.models import Person
from app.schemas.profile import PersonCard
from app.schemas.social import FriendRequests, InviteIn, PlanCreate, PlanOut, PlanUpdate, RespondIn
from app.services import profile, social

router = APIRouter(prefix="/api", tags=["social"])
Me = Annotated[Person, Depends(current_person)]


@router.get("/friends")
def list_friends(me: Me, db: DbSession) -> list[PersonCard]:
    return [profile.card(p) for p in social.friends(db, me)]


@router.get("/friends/requests")
def list_requests(me: Me, db: DbSession) -> FriendRequests:
    received, sent = social.requests(db, me)
    return FriendRequests(received=[profile.card(p) for p in received], sent=[profile.card(p) for p in sent])


@router.post("/friends/{username}")
def add_friend(username: str, me: Me, db: DbSession) -> dict[str, str]:
    """Envía la solicitud; si esa persona ya te había enviado una, quedan como amigos."""
    relation = social.send_request(db, me, profile.find_person(db, username))
    db.commit()
    return {"relation": relation}


@router.post("/friends/{username}/accept", status_code=status.HTTP_204_NO_CONTENT)
def accept_friend(username: str, me: Me, db: DbSession) -> None:
    social.respond(db, me, profile.find_person(db, username), accept=True)
    db.commit()


@router.post("/friends/{username}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_friend(username: str, me: Me, db: DbSession) -> None:
    social.respond(db, me, profile.find_person(db, username), accept=False)
    db.commit()


@router.delete("/friends/{username}", status_code=status.HTTP_204_NO_CONTENT)
def remove_friend(username: str, me: Me, db: DbSession) -> None:
    """Termina la amistad o cancela la solicitud que enviaste."""
    social.remove(db, me, profile.find_person(db, username))
    db.commit()


# --- Planes -----------------------------------------------------------------------------------------


def _out(db, me: Person, plan_uuid) -> PlanOut:
    db.expire_all()
    return social.plan_out(db, me, social.get_plan(db, me, plan_uuid))


@router.get("/plans")
def list_plans(me: Me, db: DbSession, include_past: bool = False) -> list[PlanOut]:
    """Planes que organizas o a los que te invitaron, del más próximo al más lejano."""
    return [social.plan_out(db, me, p) for p in social.list_plans(db, me, include_past)]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
def create_plan(data: PlanCreate, me: Me, db: DbSession) -> PlanOut:
    plan = social.create_plan(db, me, data)
    db.commit()
    return _out(db, me, plan.uuid)


@router.get("/plans/{plan_uuid}")
def get_plan(plan_uuid: UUID, me: Me, db: DbSession) -> PlanOut:
    return social.plan_out(db, me, social.get_plan(db, me, plan_uuid))


@router.patch("/plans/{plan_uuid}")
def update_plan(plan_uuid: UUID, data: PlanUpdate, me: Me, db: DbSession) -> PlanOut:
    social.update_plan(db, me, social.get_plan(db, me, plan_uuid, host_only=True), data.model_dump(exclude_unset=True))
    db.commit()
    return _out(db, me, plan_uuid)


@router.delete("/plans/{plan_uuid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_uuid: UUID, me: Me, db: DbSession) -> None:
    social.delete_plan(social.get_plan(db, me, plan_uuid, host_only=True))
    db.commit()


@router.post("/plans/{plan_uuid}/participants")
def invite(plan_uuid: UUID, data: InviteIn, me: Me, db: DbSession) -> PlanOut:
    social.invite(db, me, social.get_plan(db, me, plan_uuid, host_only=True), data.usernames)
    db.commit()
    return _out(db, me, plan_uuid)


@router.delete("/plans/{plan_uuid}/participants/{username}", status_code=status.HTTP_204_NO_CONTENT)
def remove_participant(plan_uuid: UUID, username: str, me: Me, db: DbSession) -> None:
    social.remove_participant(db, me, social.get_plan(db, me, plan_uuid), username)
    db.commit()


@router.post("/plans/{plan_uuid}/respond")
def respond(plan_uuid: UUID, data: RespondIn, me: Me, db: DbSession) -> PlanOut:
    """Aceptar (con un outfit propio opcional) o rechazar la invitación."""
    social.respond_plan(db, me, social.get_plan(db, me, plan_uuid), data.status, data.outfit)
    db.commit()
    return _out(db, me, plan_uuid)


@router.get("/plans/{plan_uuid}/outfits/{outfit_uuid}/image", response_class=FileResponse)
def plan_outfit_image(plan_uuid: UUID, outfit_uuid: UUID, me: Me, db: DbSession) -> FileResponse:
    plan = social.get_plan(db, me, plan_uuid)
    return files.send(social.plan_outfit_image(db, me, plan, outfit_uuid), missing="This outfit has no image")
