"""Amistades y planes."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import _Strict, check_username
from app.schemas.profile import PersonCard

Usernames = list[str]


def _usernames(values: list[str]) -> list[str]:
    return list(dict.fromkeys(check_username(v) for v in values))  # sin repetidos, en orden


def _utc(value: datetime | None) -> datetime | None:
    """Fechas con zona se pasan a UTC; sin zona se toman como UTC. MySQL las guarda sin zona."""
    if value is not None and value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value


class FriendRequests(BaseModel):
    received: list[PersonCard]
    sent: list[PersonCard]


class PlanCreate(_Strict):
    title: str = Field(min_length=1, max_length=80)
    starts_at: datetime
    outfit: UUID | None = None
    invite: Usernames = Field(default_factory=list, max_length=30)

    _invite = field_validator("invite")(lambda cls, v: _usernames(v))
    _starts = field_validator("starts_at")(lambda cls, v: _utc(v))


class PlanUpdate(_Strict):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    starts_at: datetime | None = None
    outfit: UUID | None = None

    _starts = field_validator("starts_at")(lambda cls, v: _utc(v))


class InviteIn(_Strict):
    usernames: Usernames = Field(min_length=1, max_length=30)

    _usernames = field_validator("usernames")(lambda cls, v: _usernames(v))


class RespondIn(_Strict):
    status: Literal["accepted", "declined"]
    outfit: UUID | None = None


class OutfitRef(BaseModel):
    """Nombre del outfit y su captura, visible para quienes están en el plan."""

    uuid: UUID
    name: str
    image_url: str | None


class ParticipantOut(BaseModel):
    person: PersonCard
    status: Literal["invited", "accepted", "declined"]
    outfit: OutfitRef | None


class PlanOut(BaseModel):
    uuid: UUID
    title: str
    starts_at: datetime
    host: PersonCard
    is_host: bool
    outfit: OutfitRef | None
    participants: list[ParticipantOut]
    created_at: datetime
    updated_at: datetime
