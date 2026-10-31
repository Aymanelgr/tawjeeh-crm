from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import LandingPage, LandingPageSection
from app.schemas.landing import LandingPageCreate, LandingPageRead, LandingPageUpdate

router = APIRouter(prefix="/landing-pages", tags=["landing-pages"])


def replace_sections(db: Session, landing: LandingPage, sections) -> None:
    landing.sections.clear()
    db.flush()
    for section in sorted(sections, key=lambda item: item.position):
        landing.sections.append(LandingPageSection(**section.model_dump()))


@router.get("", response_model=list[LandingPageRead])
def list_landing_pages(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    return list(
        db.execute(
            select(LandingPage)
            .options(selectinload(LandingPage.sections))
            .order_by(LandingPage.created_at.desc())
        )
        .unique()
        .scalars()
    )


@router.post("", response_model=LandingPageRead, status_code=status.HTTP_201_CREATED)
def create_landing_page(
    payload: LandingPageCreate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    data = payload.model_dump(exclude={"sections"})
    landing = LandingPage(**data)
    db.add(landing)
    try:
        db.flush()
        replace_sections(db, landing, payload.sections)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Landing-page name or slug already exists") from exc
    return db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == landing.id)
    ).scalar_one()


@router.get("/{landing_id}", response_model=LandingPageRead)
def get_landing_page(
    landing_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    landing = db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == landing_id)
    ).scalar_one_or_none()
    if not landing:
        raise HTTPException(status_code=404, detail="Landing page not found")
    return landing


@router.put("/{landing_id}", response_model=LandingPageRead)
def update_landing_page(
    landing_id: str,
    payload: LandingPageUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    landing = db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == landing_id)
    ).scalar_one_or_none()
    if not landing:
        raise HTTPException(status_code=404, detail="Landing page not found")
    updates = payload.model_dump(exclude_unset=True, exclude={"sections"})
    for field, value in updates.items():
        setattr(landing, field, value)
    try:
        if payload.sections is not None:
            replace_sections(db, landing, payload.sections)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Landing-page name, slug or section position conflicts") from exc
    return db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == landing_id)
    ).scalar_one()


@router.post("/{landing_id}/duplicate", response_model=LandingPageRead, status_code=status.HTTP_201_CREATED)
def duplicate_landing_page(
    landing_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    source = db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == landing_id)
    ).scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Landing page not found")
    copy = LandingPage(
        name=f"{source.name} - copie {uuid.uuid4().hex[:6]}",
        slug=f"{source.slug}-copy-{uuid.uuid4().hex[:6]}",
        title=source.title,
        subtitle=source.subtitle,
        active=False,
        published=False,
        form_config=source.form_config,
    )
    copy.sections = [
        LandingPageSection(image_url=section.image_url, alt_text=section.alt_text, position=section.position)
        for section in source.sections
    ]
    db.add(copy)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create a unique landing-page copy") from exc
    return db.execute(
        select(LandingPage).options(selectinload(LandingPage.sections)).where(LandingPage.id == copy.id)
    ).scalar_one()


@router.delete("/{landing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_landing_page(
    landing_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
):
    landing = db.get(LandingPage, landing_id)
    if not landing:
        raise HTTPException(status_code=404, detail="Landing page not found")
    db.delete(landing)
    db.commit()
