from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.jobs import generate_recommendations
from app.models import Agent, Lead, LeadHistory, LeadNote, Product, Purchase
from app.schemas.lead import (
    LeadDetail,
    LeadList,
    LeadRead,
    LeadUpdate,
    NoteCreate,
    NoteRead,
    PurchaseCreate,
    PurchaseRead,
)
from app.services.queue import enqueue_recommendation
from app.services.scoring import calculate_lead_score
from app.services.settings import get_application_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/leads", tags=["leads"])

DETAIL_OPTIONS = (
    selectinload(Lead.notes),
    selectinload(Lead.history),
    selectinload(Lead.recommendations),
    selectinload(Lead.purchases),
)


def agent_display_names(db: Session) -> dict[str, str]:
    return {agent.username: agent.display_name for agent in db.execute(select(Agent)).scalars()}


def enrich_lead(lead: Lead, agents: dict[str, str]) -> LeadRead:
    payload = LeadRead.model_validate(lead)
    username = lead.assigned_agent_username
    if username:
        payload.assigned_agent_display_name = agents.get(username, username)
    return payload


def enrich_detail(lead: Lead, agents: dict[str, str]) -> LeadDetail:
    payload = LeadDetail.model_validate(lead)
    username = lead.assigned_agent_username
    if username:
        payload.assigned_agent_display_name = agents.get(username, username)
    return payload


def enforce_lead_access(lead: Lead, user: CurrentUser) -> None:
    if "admin" in user.roles or "manager" in user.roles:
        return
    if "sales_agent" in user.roles and lead.assigned_agent_username == user.username:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This lead is not assigned to you")


@router.get("", response_model=LeadList)
def list_leads(
    search: str | None = None,
    lead_status: str | None = Query(default=None, alias="status"),
    assigned_agent: str | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    sort_by: str = Query(default="created_at", pattern="^(created_at|score|status|last_name)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    filters = []
    if "sales_agent" in user.roles and not user.roles.intersection({"admin", "manager"}):
        filters.append(Lead.assigned_agent_username == user.username)
    elif assigned_agent:
        filters.append(Lead.assigned_agent_username == assigned_agent)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Lead.first_name.ilike(pattern),
                Lead.last_name.ilike(pattern),
                Lead.email.ilike(pattern),
                Lead.phone.ilike(pattern),
            )
        )
    if lead_status:
        filters.append(Lead.status == lead_status)
    if min_score is not None:
        filters.append(Lead.score >= min_score)

    total = db.scalar(select(func.count()).select_from(Lead).where(*filters)) or 0
    sort_columns = {
        "created_at": Lead.created_at,
        "score": Lead.score,
        "status": Lead.status,
        "last_name": Lead.last_name,
    }
    sort_column = sort_columns[sort_by]
    ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()
    items = list(
        db.execute(
            select(Lead)
            .where(*filters)
            .order_by(ordering, Lead.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    agents = agent_display_names(db)
    return LeadList(
        items=[enrich_lead(item, agents) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{lead_id}", response_model=LeadDetail)
def get_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.execute(select(Lead).options(*DETAIL_OPTIONS).where(Lead.id == lead_id)).scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    return enrich_detail(lead, agent_display_names(db))


@router.patch("/{lead_id}", response_model=LeadDetail)
def update_lead(
    lead_id: str,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.execute(select(Lead).options(*DETAIL_OPTIONS).where(Lead.id == lead_id)).scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    updates = payload.model_dump(exclude_unset=True)
    if "assigned_agent_username" in updates:
        if not user.roles.intersection({"admin", "manager"}):
            raise HTTPException(status_code=403, detail="Only a manager can reassign a lead")
        assigned_username = updates["assigned_agent_username"]
        if assigned_username:
            agent = db.execute(
                select(Agent).where(Agent.username == assigned_username, Agent.active.is_(True))
            ).scalar_one_or_none()
            if not agent:
                raise HTTPException(status_code=422, detail="Assigned advisor does not exist or is inactive")

    score_fields = {
        "program",
        "academic_score",
        "budget",
        "financing_capacity",
        "financing_source",
        "french_level",
        "english_level",
        "motivation",
        "study_objectives",
        "open_answers",
    }
    recommendation_fields = score_fields | {"certificates", "languages"}
    changed_fields: set[str] = set()
    for field, value in updates.items():
        old_value = getattr(lead, field)
        if old_value == value:
            continue
        changed_fields.add(field)
        db.add(
            LeadHistory(
                lead_id=lead.id,
                actor_username=user.username,
                field_name=field,
                old_value=json.dumps(old_value, ensure_ascii=False, default=str) if old_value is not None else None,
                new_value=json.dumps(value, ensure_ascii=False, default=str) if value is not None else None,
            )
        )
        setattr(lead, field, value)

    needs_scoring = bool(score_fields.intersection(changed_fields))
    needs_recommendation = bool(recommendation_fields.intersection(changed_fields))
    if needs_scoring:
        old_score = lead.score
        lead.score, lead.score_breakdown, lead.purchase_probability = calculate_lead_score(
            lead,
            get_application_settings(db).scoring_config,
        )
        db.add(
            LeadHistory(
                lead_id=lead.id,
                actor_username="system",
                field_name="score",
                old_value=str(old_score),
                new_value=str(lead.score),
            )
        )
    if needs_recommendation:
        lead.recommendation_status = "pending"
    db.commit()
    if needs_recommendation:
        try:
            enqueue_recommendation(lead.id)
        except Exception:
            lead.recommendation_status = "queue_failed"
            db.commit()
    refreshed = db.execute(select(Lead).options(*DETAIL_OPTIONS).where(Lead.id == lead_id)).scalar_one()
    return enrich_detail(refreshed, agent_display_names(db))


@router.post("/{lead_id}/notes", response_model=NoteRead, status_code=status.HTTP_201_CREATED)
def add_note(
    lead_id: str,
    payload: NoteCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    note = LeadNote(lead_id=lead.id, author_username=user.username, content=payload.content)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.post("/{lead_id}/recalculate", response_model=LeadDetail)
def recalculate_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    old_score = lead.score
    lead.score, lead.score_breakdown, lead.purchase_probability = calculate_lead_score(
        lead,
        get_application_settings(db).scoring_config,
    )
    lead.recommendation_status = "pending"
    db.add(
        LeadHistory(
            lead_id=lead.id,
            actor_username=user.username,
            field_name="score",
            old_value=str(old_score),
            new_value=str(lead.score),
        )
    )
    db.commit()
    try:
        enqueue_recommendation(lead.id)
    except Exception:
        lead.recommendation_status = "queue_failed"
        db.commit()
    return db.execute(select(Lead).options(*DETAIL_OPTIONS).where(Lead.id == lead_id)).scalar_one()


@router.post("/{lead_id}/recommend", response_model=LeadDetail)
def request_recommendation(
    lead_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)

    try:
        result = generate_recommendations(lead.id, allow_fallback=False)
    except Exception as exc:  # noqa: BLE001
        logger.exception("AI recommendation failed for lead %s", lead_id)
        raise HTTPException(
            status_code=503,
            detail=f"AI recommendation failed: {exc}",
        ) from exc

    if result.get("status") == "missing":
        raise HTTPException(status_code=404, detail="Lead not found")

    refreshed = db.execute(select(Lead).options(*DETAIL_OPTIONS).where(Lead.id == lead_id)).scalar_one()
    return enrich_detail(refreshed, agent_display_names(db))


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(lead)
    db.commit()
    return None


@router.post("/{lead_id}/purchases", response_model=PurchaseRead, status_code=status.HTTP_201_CREATED)
def add_purchase(
    lead_id: str,
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if not product.active:
        raise HTTPException(status_code=422, detail="Inactive products cannot be purchased")
    purchase = Purchase(lead_id=lead.id, **payload.model_dump())
    db.add(purchase)
    if payload.status == "paid" and lead.status != "Client":
        db.add(
            LeadHistory(
                lead_id=lead.id,
                actor_username=user.username,
                field_name="status",
                old_value=lead.status,
                new_value="Client",
            )
        )
        lead.status = "Client"
    db.commit()
    db.refresh(purchase)
    return purchase
