from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

ApplicationRole = Literal["admin", "manager", "sales_agent"]


def strong_password(value: str) -> str:
    if not any(character.isupper() for character in value):
        raise ValueError("Password must contain an uppercase letter")
    if not any(character.islower() for character in value):
        raise ValueError("Password must contain a lowercase letter")
    if not any(character.isdigit() for character in value):
        raise ValueError("Password must contain a number")
    return value


class RoleRead(BaseModel):
    name: ApplicationRole
    description: str


class UserRead(BaseModel):
    id: str
    username: str
    email: str
    first_name: str
    last_name: str
    display_name: str
    enabled: bool
    email_verified: bool
    roles: list[ApplicationRole]
    required_actions: list[str]
    created_at: int | None = None


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    role: ApplicationRole
    initial_password: str = Field(min_length=12, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("initial_password")
    @classmethod
    def validate_initial_password(cls, value: str) -> str:
        return strong_password(value)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=80)
    last_name: str | None = Field(default=None, min_length=1, max_length=80)
    role: ApplicationRole | None = None
    enabled: bool | None = None

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_optional_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else value


class SelfProfileUpdate(BaseModel):
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_profile_name(cls, value: str) -> str:
        return value.strip()


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return strong_password(value)


class PasswordReset(BaseModel):
    temporary_password: str = Field(min_length=12, max_length=128)

    @field_validator("temporary_password")
    @classmethod
    def validate_temporary_password(cls, value: str) -> str:
        return strong_password(value)
