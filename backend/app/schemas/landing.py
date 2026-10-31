from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class SectionCreate(BaseModel):
    image_url: str = Field(min_length=1, max_length=500)

    @field_validator("image_url")
    @classmethod
    def validate_local_image_url(cls, value: str) -> str:
        if value.startswith("/media/"):
            return value
        raise ValueError("Landing-page images must be uploaded to the Tawjeeh media store")
    alt_text: str = Field(default="", max_length=250)
    position: int = Field(default=0, ge=0)


class SectionRead(ORMModel):
    id: str
    image_url: str
    alt_text: str
    position: int


class LandingPageCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", min_length=2, max_length=160)
    title: str = Field(min_length=2, max_length=200)
    subtitle: str = Field(default="", max_length=2000)
    active: bool = True
    published: bool = False
    form_config: dict = Field(default_factory=dict)
    sections: list[SectionCreate] = Field(default_factory=list)


class LandingPageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", min_length=2, max_length=160)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    subtitle: str | None = Field(default=None, max_length=2000)
    active: bool | None = None
    published: bool | None = None
    form_config: dict | None = None
    sections: list[SectionCreate] | None = None


class LandingPageRead(ORMModel):
    id: str
    name: str
    slug: str
    title: str
    subtitle: str
    active: bool
    published: bool
    form_config: dict
    sections: list[SectionRead]
    created_at: datetime
    updated_at: datetime


class PublicLandingPage(ORMModel):
    slug: str
    title: str
    subtitle: str
    sections: list[SectionRead]
    form_config: dict
