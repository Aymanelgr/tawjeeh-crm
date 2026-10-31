from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


def validate_product_image(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = value.strip()
    if value.startswith("/media/"):
        return value
    raise ValueError("Product images must be uploaded to the Tawjeeh media store")


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=5000)
    price: Decimal = Field(ge=0)
    active: bool = True
    image_url: str | None = None

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str | None) -> str | None:
        return validate_product_image(value)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    price: Decimal | None = Field(default=None, ge=0)
    active: bool | None = None
    image_url: str | None = None

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str | None) -> str | None:
        return validate_product_image(value)


class ProductRead(ORMModel):
    id: str
    name: str
    category: str
    description: str
    price: Decimal
    active: bool
    image_url: str | None
    created_at: datetime
    updated_at: datetime
