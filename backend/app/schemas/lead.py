from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel

LeadStatus = Literal["Nouveau", "À contacter", "Contacté", "Qualifié", "Opportunité", "Client", "Perdu"]


class LeadSubmission(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=6, max_length=50)
    email: EmailStr
    city: str = Field(default="", max_length=120)
    program: str = Field(default="", max_length=200)
    academic_score: float = Field(default=0, ge=0, le=20)
    budget: Decimal = Field(default=0, ge=0)
    financing_capacity: str = Field(default="", max_length=120)
    financing_source: str = Field(default="", max_length=120)
    french_level: str = Field(default="A1", max_length=20)
    english_level: str = Field(default="A1", max_length=20)
    certificates: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    motivation: str = Field(default="", max_length=5000)
    study_objectives: str = Field(default="", max_length=5000)
    open_answers: dict = Field(default_factory=dict)
    consent_given: Literal[True]


class LeadUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, min_length=6, max_length=50)
    email: EmailStr | None = None
    city: str | None = Field(default=None, max_length=120)
    status: LeadStatus | None = None
    assigned_agent_username: str | None = None
    program: str | None = Field(default=None, max_length=200)
    academic_score: float | None = Field(default=None, ge=0, le=20)
    budget: Decimal | None = Field(default=None, ge=0)
    financing_capacity: str | None = Field(default=None, max_length=120)
    financing_source: str | None = Field(default=None, max_length=120)
    french_level: str | None = Field(default=None, max_length=20)
    english_level: str | None = Field(default=None, max_length=20)
    certificates: list[str] | None = None
    languages: list[str] | None = None
    motivation: str | None = Field(default=None, max_length=5000)
    study_objectives: str | None = Field(default=None, max_length=5000)
    open_answers: dict | None = None


class NoteCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


class NoteRead(ORMModel):
    id: str
    author_username: str
    content: str
    created_at: datetime


class HistoryRead(ORMModel):
    id: str
    actor_username: str
    field_name: str
    old_value: str | None
    new_value: str | None
    created_at: datetime


class RecommendationRead(ORMModel):
    id: str
    product_id: str | None
    product_name: str
    rank: int
    confidence: float
    justification: str
    source: str
    model_name: str | None
    prompt_version: str
    created_at: datetime


PurchaseStatus = Literal["pending", "paid", "cancelled", "refunded"]


class PurchaseCreate(BaseModel):
    product_id: str
    amount: Decimal = Field(gt=0)
    status: PurchaseStatus = "paid"


class PurchaseUpdate(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    status: PurchaseStatus | None = None


class PurchaseRead(ORMModel):
    id: str
    product_id: str
    product_name: str | None = None
    amount: Decimal
    status: str
    purchased_at: datetime


class LeadRead(ORMModel):
    id: str
    first_name: str
    last_name: str
    phone: str
    email: str
    city: str
    program: str
    academic_score: float
    budget: Decimal
    financing_capacity: str
    financing_source: str
    french_level: str
    english_level: str
    certificates: list
    languages: list
    motivation: str
    study_objectives: str
    open_answers: dict
    consent_given: bool
    consent_text_version: str
    consent_at: datetime | None
    source_landing_page_id: str | None
    assigned_agent_username: str | None
    assigned_agent_display_name: str | None = None
    score: int
    score_breakdown: dict
    purchase_probability: float
    status: str
    recommendation_status: str
    created_at: datetime
    updated_at: datetime


class LeadDetail(LeadRead):
    notes: list[NoteRead]
    history: list[HistoryRead]
    recommendations: list[RecommendationRead]
    purchases: list[PurchaseRead]


class LeadList(BaseModel):
    items: list[LeadRead]
    total: int
    page: int
    page_size: int


class LeadCreated(BaseModel):
    id: str
    assigned_agent_username: str | None
    score: int
    status: str
    recommendation_status: str
    message: str
