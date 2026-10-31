from __future__ import annotations

from pydantic import BaseModel


class NamedCount(BaseModel):
    name: str
    count: int


class DashboardSummary(BaseModel):
    total_leads: int
    new_leads: int
    average_score: float
    conversion_rate: float
    leads_by_status: list[NamedCount]
    leads_by_landing_page: list[NamedCount]
    most_recommended_products: list[NamedCount]
    most_sold_products: list[NamedCount]
    leads_over_time: list[NamedCount]
