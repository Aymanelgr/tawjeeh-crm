from __future__ import annotations

from sqlalchemy import JSON, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.entities import TimestampMixin


class ApplicationSettings(Base, TimestampMixin):
    __tablename__ = "application_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    organization_name: Mapped[str] = mapped_column(String(160), default="Tawjeeh CRM")
    default_language: Mapped[str] = mapped_column(String(10), default="en")
    currency_code: Mapped[str] = mapped_column(String(10), default="MAD")
    timezone: Mapped[str] = mapped_column(String(80), default="Africa/Casablanca")
    consent_text_en: Mapped[str] = mapped_column(
        Text,
        default="I agree that my information may be used to contact me and prepare my guidance plan.",
    )
    consent_text_fr: Mapped[str] = mapped_column(
        Text,
        default="J’accepte que mes informations soient utilisées pour me contacter et préparer mon plan d’orientation.",
    )
    scoring_config: Mapped[dict] = mapped_column(JSON, default=dict)
