"""Cuerpos de /api/account y de los enlaces que llegan por correo."""

from pydantic import EmailStr, Field, field_validator

from app.schemas.auth import _Strict, check_phone

Password = Field(min_length=8, max_length=128)


class AccountUpdate(_Strict):
    phone: str | None = None

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return check_phone(value)


class PasswordChange(_Strict):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Password


class EmailChange(_Strict):
    new_email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("new_email")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()


class PasswordConfirm(_Strict):
    password: str = Field(min_length=1, max_length=128)


class TokenIn(_Strict):
    token: str = Field(min_length=10, max_length=200)


class ResetRequest(_Strict):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()


class ResetConfirm(TokenIn):
    new_password: str = Password
