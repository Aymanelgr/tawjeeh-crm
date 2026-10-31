from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class SettingsUpdate(BaseModel):
    organization_name: str | None = Field(default=None, min_length=2, max_length=160)
    default_language: str | None = Field(default=None, pattern="^(en|fr)$")
    currency_code: str | None = Field(default=None, min_length=3, max_length=10)
    timezone: str | None = Field(default=None, min_length=2, max_length=80)
    consent_text_en: str | None = Field(default=None, min_length=10, max_length=2000)
    consent_text_fr: str | None = Field(default=None, min_length=10, max_length=2000)
    scoring_config: dict | None = None

    @field_validator("currency_code")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else value


class SettingsRead(ORMModel):
    id: int
    organization_name: str
    default_language: str
    currency_code: str
    timezone: str
    consent_text_en: str
    consent_text_fr: str
    scoring_config: dict
    updated_at: datetime


class PublicMetadata(BaseModel):
    organization_name: str
    default_language: str
    currency_code: str
    timezone: str
    consent_text_en: str
    consent_text_fr: str
    lead_statuses: list[str]
    language_levels: list[str]
    financing_options: list[str]
    purchase_statuses: list[str]
    score_weights: dict[str, int]
