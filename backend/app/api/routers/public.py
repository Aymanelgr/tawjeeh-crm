from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models import LandingPage, Lead, PasswordResetRequest
from app.schemas.landing import PublicLandingPage
from app.schemas.lead import LeadCreated, LeadSubmission
from app.schemas.password_reset_request import PasswordHelpAccepted, PasswordHelpCreate
from app.services.assignment import assign_next_agent
from app.services.keycloak_admin import KeycloakAdminError, get_keycloak_admin
from app.services.queue import enqueue_recommendation, get_redis
from app.services.rate_limit import enforce_password_rate_limit, enforce_public_rate_limit
from app.services.scoring import calculate_lead_score
from app.services.settings import get_application_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/public", tags=["public"])


@router.post(
    "/password-help",
    response_model=PasswordHelpAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_help(
    payload: PasswordHelpCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> PasswordHelpAccepted:
    enforce_password_rate_limit(request, get_redis())
    try:
        user = get_keycloak_admin().find_application_user(payload.username)
    except KeycloakAdminError as exc:
        logger.exception("Identity lookup failed while recording a password-help request")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password assistance is temporarily unavailable. Please contact an administrator.",
        ) from exc

    if user and user.enabled:
        pending = db.execute(
            select(PasswordResetRequest).where(
                PasswordResetRequest.keycloak_user_id == user.id,
                PasswordResetRequest.status == "pending",
            )
        ).scalar_one_or_none()
        if not pending:
            db.add(
                PasswordResetRequest(
                    keycloak_user_id=user.id,
                    username=user.username,
                    email=user.email,
                )
            )
            db.commit()
    return PasswordHelpAccepted(
        message="If this account exists, an administrator has been notified."
    )


@router.get("/landing-pages/{slug}", response_model=PublicLandingPage)
def get_public_landing(slug: str, db: Session = Depends(get_db)) -> PublicLandingPage:
    landing = db.execute(
        select(LandingPage)
        .options(selectinload(LandingPage.sections))
        .where(LandingPage.slug == slug, LandingPage.active.is_(True), LandingPage.published.is_(True))
    ).scalar_one_or_none()
    if not landing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Landing page not found")
    return PublicLandingPage.model_validate(landing)


@router.post("/landing-pages/{slug}/submit", response_model=LeadCreated, status_code=status.HTTP_201_CREATED)
def submit_lead(slug: str, payload: LeadSubmission, request: Request, db: Session = Depends(get_db)) -> LeadCreated:
    enforce_public_rate_limit(request, get_redis())
    landing = db.execute(
        select(LandingPage).where(
            LandingPage.slug == slug,
            LandingPage.active.is_(True),
            LandingPage.published.is_(True),
        )
    ).scalar_one_or_none()
    if not landing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Landing page not found")

    assigned_agent = assign_next_agent(db)
    lead = Lead(
        **payload.model_dump(),
        consent_text_version="v1",
        consent_at=datetime.now(UTC),
        source_landing_page_id=landing.id,
        assigned_agent_username=assigned_agent,
    )
    score, breakdown, probability = calculate_lead_score(lead, get_application_settings(db).scoring_config)
    lead.score = score
    lead.score_breakdown = breakdown
    lead.purchase_probability = probability
    lead.recommendation_status = "pending"
    db.add(lead)
    db.commit()
    db.refresh(lead)

    try:
        enqueue_recommendation(lead.id)
    except Exception:  # noqa: BLE001
        logger.exception("Could not enqueue AI recommendation for lead %s", lead.id)
        lead.recommendation_status = "queue_failed"
        db.commit()

    return LeadCreated(
        id=lead.id,
        assigned_agent_username=lead.assigned_agent_username,
        score=lead.score,
        status=lead.status,
        recommendation_status=lead.recommendation_status,
        message="Your request has been received. An advisor will contact you shortly.",
    )
