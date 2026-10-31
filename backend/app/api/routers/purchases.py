from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.routers.leads import enforce_lead_access
from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import Lead, LeadHistory, Purchase
from app.schemas.lead import PurchaseRead, PurchaseUpdate

router = APIRouter(prefix="/leads", tags=["purchases"])


@router.patch("/{lead_id}/purchases/{purchase_id}", response_model=PurchaseRead)
def update_purchase(
    lead_id: str,
    purchase_id: str,
    payload: PurchaseUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    enforce_lead_access(lead, user)
    purchase = db.execute(
        select(Purchase)
        .options(selectinload(Purchase.product))
        .where(Purchase.id == purchase_id, Purchase.lead_id == lead_id)
    ).scalar_one_or_none()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(purchase, field, value)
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
    result = PurchaseRead.model_validate(purchase)
    result.product_name = purchase.product.name
    return result
