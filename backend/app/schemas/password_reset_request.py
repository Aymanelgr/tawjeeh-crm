from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PasswordHelpCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip()


class PasswordHelpAccepted(BaseModel):
    message: str


class PasswordResetRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    keycloak_user_id: str
    username: str
    email: str
    status: str
    created_at: datetime
    resolved_at: datetime | None
    resolved_by: str | None


class PasswordResetRequestUpdate(BaseModel):
    status: Literal["completed", "dismissed"]
