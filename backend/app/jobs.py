from __future__ import annotations

import logging

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Lead, Product, Recommendation
from app.services.ai import PROMPT_VERSION, recommend_products

logger = logging.getLogger(__name__)


def generate_recommendations(lead_id: str, allow_fallback: bool = True) -> dict[str, object]:
    settings = get_settings()
    with SessionLocal() as db:
        lead = db.get(Lead, lead_id)
        if not lead:
            return {"status": "missing", "lead_id": lead_id}
        products = list(db.execute(select(Product).where(Product.active.is_(True))).scalars())
        lead.recommendation_status = "processing"
        db.commit()
        try:
            suggestions, source, raw = recommend_products(lead, products, allow_fallback=allow_fallback)
            db.execute(delete(Recommendation).where(Recommendation.lead_id == lead.id))
            for rank, suggestion in enumerate(suggestions, start=1):
                db.add(
                    Recommendation(
                        lead_id=lead.id,
                        product_id=suggestion.product_id,
                        product_name=suggestion.product_name,
                        rank=rank,
                        confidence=suggestion.confidence,
                        justification=suggestion.justification,
                        source=source,
                        model_name=settings.ai_model if source == "ai" else None,
                        prompt_version=PROMPT_VERSION,
                        raw_response=raw,
                    )
                )
            lead.recommendation_status = "completed"
            db.commit()
            return {"status": "completed", "source": source, "count": len(suggestions), "lead_id": lead_id}
        except Exception:  # noqa: BLE001
            logger.exception("Recommendation job failed for lead %s", lead_id)
            lead.recommendation_status = "failed"
            db.commit()
            raise
