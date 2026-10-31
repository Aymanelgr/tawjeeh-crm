from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import LandingPage, Lead, Product, Purchase, Recommendation
from app.schemas.dashboard import DashboardSummary, NamedCount

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    total = db.scalar(select(func.count()).select_from(Lead)) or 0
    new_leads = db.scalar(select(func.count()).select_from(Lead).where(Lead.status == "Nouveau")) or 0
    average_score = float(db.scalar(select(func.coalesce(func.avg(Lead.score), 0))) or 0)
    clients = db.scalar(select(func.count()).select_from(Lead).where(Lead.status == "Client")) or 0
    conversion_rate = round((clients / total * 100), 2) if total else 0.0

    status_rows = db.execute(select(Lead.status, func.count()).group_by(Lead.status))
    by_status = [NamedCount(name=name, count=count) for name, count in status_rows]
    by_landing = [
        NamedCount(name=name or "Direct", count=count)
        for name, count in db.execute(
            select(LandingPage.name, func.count(Lead.id))
            .select_from(Lead)
            .join(LandingPage, Lead.source_landing_page_id == LandingPage.id, isouter=True)
            .group_by(LandingPage.name)
        )
    ]
    recommended = [
        NamedCount(name=name, count=count)
        for name, count in db.execute(
            select(Recommendation.product_name, func.count())
            .group_by(Recommendation.product_name)
            .order_by(func.count().desc())
            .limit(5)
        )
    ]
    sold = [
        NamedCount(name=name, count=count)
        for name, count in db.execute(
            select(Product.name, func.count(Purchase.id))
            .join(Product, Purchase.product_id == Product.id)
            .group_by(Product.name)
            .order_by(func.count(Purchase.id).desc())
            .limit(5)
        )
    ]
    over_time = [
        NamedCount(name=str(day), count=count)
        for day, count in db.execute(
            select(func.date(Lead.created_at), func.count())
            .where(Lead.created_at >= datetime.now(UTC) - timedelta(days=29))
            .group_by(func.date(Lead.created_at))
            .order_by(func.date(Lead.created_at))
        )
    ]
    return DashboardSummary(
        total_leads=total,
        new_leads=new_leads,
        average_score=round(average_score, 2),
        conversion_rate=conversion_rate,
        leads_by_status=by_status,
        leads_by_landing_page=by_landing,
        most_recommended_products=recommended,
        most_sold_products=sold,
        leads_over_time=over_time,
    )
