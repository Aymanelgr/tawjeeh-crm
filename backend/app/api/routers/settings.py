from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.schemas.settings import PublicMetadata, SettingsRead, SettingsUpdate
from app.services.settings import (
    DEFAULT_SCORING_CONFIG,
    FINANCING_OPTIONS,
    LANGUAGE_LEVELS,
    LEAD_STATUSES,
    PURCHASE_STATUSES,
    get_application_settings,
)

router = APIRouter(tags=["settings"])


@router.get("/metadata", response_model=PublicMetadata)
def public_metadata(db: Session = Depends(get_db)) -> PublicMetadata:
    settings = get_application_settings(db)
    config = settings.scoring_config or DEFAULT_SCORING_CONFIG
    return PublicMetadata(
        organization_name=settings.organization_name,
        default_language=settings.default_language,
        currency_code=settings.currency_code,
        timezone=settings.timezone,
        consent_text_en=settings.consent_text_en,
        consent_text_fr=settings.consent_text_fr,
        lead_statuses=LEAD_STATUSES,
        language_levels=LANGUAGE_LEVELS,
        financing_options=FINANCING_OPTIONS,
        purchase_statuses=PURCHASE_STATUSES,
        score_weights=config.get("weights", DEFAULT_SCORING_CONFIG["weights"]),
    )


@router.get("/settings", response_model=SettingsRead)
def read_settings(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
):
    return get_application_settings(db)


@router.patch("/settings", response_model=SettingsRead)
def update_settings(
    payload: SettingsUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
):
    settings = get_application_settings(db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(settings, field, value)
    db.commit()
    db.refresh(settings)
    return settings
