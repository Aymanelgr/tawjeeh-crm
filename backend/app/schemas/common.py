from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    message: str


class Pagination(BaseModel):
    total: int
    page: int
    page_size: int


class HealthResponse(BaseModel):
    status: str
    checks: dict[str, str] | None = None
    timestamp: datetime
