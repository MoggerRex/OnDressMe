"""Contrato de registro e inicio de sesión. Pydantic rechaza con 422 lo que no cumpla."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

USERNAME = re.compile(r"^[a-z0-9_.]{3,30}$")
PHONE = re.compile(r"^\+[1-9]\d{7,14}$")  # E.164: +525512345678
HEX_COLOR = re.compile(r"^#[0-9a-f]{6}$")


def check_phone(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    value = re.sub(r"[\s().-]", "", value)
    if not PHONE.match(value):
        raise ValueError("Use international format, for example +525512345678")
    return value


def check_username(value: str) -> str:
    value = value.lower()
    if not USERNAME.match(value):
        raise ValueError("3 to 30 characters: letters, numbers, '_' or '.'")
    return value


def check_hex(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.lower()
    if not HEX_COLOR.match(value):
        raise ValueError("Use #rrggbb")
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _RegisterBase(_Strict):
    email: EmailStr
    # Máximo 128: Argon2 acepta más, pero un texto gigante sería un ataque de costo.
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = None
    # Debe ser true: aceptar el aviso de privacidad vigente (se guarda en `consent`).
    accept_privacy_notice: Literal[True]

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return check_phone(value)


class RegisterPersonal(_RegisterBase):
    type: Literal["personal"]
    username: str
    name: str = Field(min_length=1, max_length=80)
    birth_date: date
    height_cm: Decimal = Field(ge=100, le=250, decimal_places=1)

    @field_validator("username")
    @classmethod
    def _username(cls, value: str) -> str:
        return check_username(value)


class RegisterStore(_RegisterBase):
    type: Literal["store"]
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)


# "type" decide cuál de los dos modelos se usa (unión discriminada).
RegisterRequest = Annotated[RegisterPersonal | RegisterStore, Field(discriminator="type")]


class LoginRequest(_Strict):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()


class PersonOut(BaseModel):
    uuid: UUID
    username: str
    name: str


class StoreOut(BaseModel):
    uuid: UUID
    name: str


class AccountOut(BaseModel):
    """Lo que la API devuelve de una cuenta. Nunca `id`, nunca `password_hash`."""

    uuid: UUID
    type: Literal["personal", "store"]
    email: str
    phone: str | None
    email_verified: bool
    person: PersonOut | None = None
    store: StoreOut | None = None
