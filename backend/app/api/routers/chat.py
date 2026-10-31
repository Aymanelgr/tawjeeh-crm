from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_roles
from app.models import Agent, Lead, Product, Purchase
from app.services.ai import ChatMessage, chat_with_ai, check_ai_health
from app.services.queue import check_redis_health, get_redis
from app.services.rate_limit import RateLimitType, enforce_chat_rate_limit, get_rate_limit_status

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatMessageInput(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    role: str = Field(default="user", pattern="^(user|assistant)$")


class ChatRequest(BaseModel):
    messages: list[ChatMessageInput]
    conversation_id: str | None = None
    lead_id: str | None = None
    include_lead_context: bool = False


class ChatResponseModel(BaseModel):
    message: str
    conversation_id: str
    tokens_used: int | None
    model: str
    source: str
    error: str | None = None
    rate_limit: dict[str, Any] | None = None


class AIHealthResponse(BaseModel):
    ai_available: bool
    ai_status: str
    ai_model: str | None
    ai_available_models: list[str]
    ai_error: str | None
    ai_latency_ms: float | None
    redis_status: str
    redis_connected: bool
    queue_length: int | None


@router.get("/health", response_model=AIHealthResponse)
def get_ai_health(
    _: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
) -> AIHealthResponse:
    """Check the health status of AI and queue services."""
    ai_status = check_ai_health()
    redis_status = check_redis_health()

    return AIHealthResponse(
        ai_available=ai_status.available,
        ai_status=ai_status.status,
        ai_model=ai_status.model,
        ai_available_models=ai_status.available_models,
        ai_error=ai_status.error_message,
        ai_latency_ms=ai_status.latency_ms,
        redis_status=redis_status.get("status", "unknown"),
        redis_connected=redis_status.get("connected", False),
        queue_length=redis_status.get("queue_length"),
    )


def get_app_stats(db: Session) -> dict[str, Any]:
    """Get current app statistics and data for AI context."""
    # Lead stats
    total_leads = db.query(func.count(Lead.id)).scalar() or 0
    leads_by_status = dict(
        db.query(Lead.status, func.count(Lead.id))
        .group_by(Lead.status)
        .all()
    )
    avg_lead_score = db.query(func.avg(Lead.score)).scalar() or 0

    # Get recent leads with details (limit to 20 for context size)
    recent_leads = db.query(Lead).order_by(Lead.created_at.desc()).limit(20).all()
    leads_list = [
        {
            "name": f"{lead.first_name} {lead.last_name}",
            "email": lead.email,
            "phone": lead.phone,
            "status": lead.status,
            "score": lead.score,
            "program": lead.program,
            "budget": float(lead.budget) if lead.budget else None,
            "city": lead.city,
        }
        for lead in recent_leads
    ]

    # Agent (user) stats
    total_agents = db.query(func.count(Agent.id)).scalar() or 0
    agents = db.query(Agent).filter(Agent.active == True).all()  # noqa: E712
    agents_list = [
        {
            "name": agent.display_name,
            "username": agent.username,
        }
        for agent in agents
    ]

    # Product stats
    total_products = db.query(func.count(Product.id)).scalar() or 0
    active_products = (
        db.query(func.count(Product.id))
        .filter(Product.active == True)  # noqa: E712
        .scalar() or 0
    )
    products = db.query(Product).filter(Product.active == True).all()  # noqa: E712
    products_list = [
        {
            "name": p.name,
            "price": float(p.price) if p.price else None,
            "category": p.category,
        }
        for p in products
    ]

    # Purchase (sales) stats
    total_purchases = db.query(func.count(Purchase.id)).scalar() or 0
    total_revenue = db.query(func.sum(Purchase.amount)).scalar() or 0

    return {
        "total_leads": total_leads,
        "leads_by_status": leads_by_status,
        "average_lead_score": round(float(avg_lead_score), 1),
        "leads": leads_list,
        "total_agents": total_agents,
        "agents": agents_list,
        "total_products": total_products,
        "active_products": active_products,
        "products": products_list,
        "total_purchases": total_purchases,
        "total_revenue": float(total_revenue) if total_revenue else 0.0,
    }


@router.post("", response_model=ChatResponseModel)
def send_chat_message(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
) -> ChatResponseModel:
    """
    Send a message to the AI assistant and get a response.

    The AI assistant can help with:
    - Understanding lead profiles
    - Recommending services
    - Answering questions about the orientation process
    - Providing professional advice

    Optionally include lead context by setting include_lead_context=true and providing lead_id.
    """
    redis = get_redis()
    enforce_chat_rate_limit(request, redis)

    conversation_id = payload.conversation_id or str(uuid.uuid4())

    # Always include app stats in context
    context: dict[str, Any] = {"app_stats": get_app_stats(db)}

    # Add specific lead context if requested
    if payload.include_lead_context and payload.lead_id:
        lead = db.get(Lead, payload.lead_id)
        if lead:
            context["current_lead"] = {
                "lead_name": f"{lead.first_name} {lead.last_name}",
                "lead_email": lead.email,
                "lead_program": lead.program,
                "lead_score": lead.score,
                "lead_status": lead.status,
                "lead_budget": float(lead.budget) if lead.budget else None,
                "lead_french_level": lead.french_level,
                "lead_english_level": lead.english_level,
                "lead_motivation": lead.motivation[:500] if lead.motivation else None,
                "lead_study_objectives": lead.study_objectives[:500] if lead.study_objectives else None,
            }

    messages = [
        ChatMessage(
            role=msg.role,
            content=msg.content,
            timestamp=datetime.now(UTC)
        )
        for msg in payload.messages
    ]

    response = chat_with_ai(
        messages=messages,
        conversation_id=conversation_id,
        context=context
    )

    rate_limit_status = get_rate_limit_status(request, redis, RateLimitType.AI_CHAT)

    return ChatResponseModel(
        message=response.message,
        conversation_id=conversation_id,
        tokens_used=response.tokens_used,
        model=response.model,
        source=response.source,
        error=response.error,
        rate_limit=rate_limit_status,
    )


class QuickPromptRequest(BaseModel):
    prompt_type: str = Field(pattern="^(summarize_lead|suggest_approach|draft_email|explain_score)$")
    lead_id: str


class QuickPromptResponse(BaseModel):
    result: str
    source: str
    error: str | None = None


@router.post("/quick", response_model=QuickPromptResponse)
def quick_prompt(
    payload: QuickPromptRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin", "manager", "sales_agent")),
) -> QuickPromptResponse:
    """
    Quick AI prompts for common tasks:
    - summarize_lead: Get a summary of the lead's profile
    - suggest_approach: Get suggestions for approaching this lead
    - draft_email: Draft an initial contact email
    - explain_score: Explain the lead's score breakdown
    """
    redis = get_redis()
    enforce_chat_rate_limit(request, redis)

    lead = db.get(Lead, payload.lead_id)
    if not lead:
        return QuickPromptResponse(
            result="Lead non trouvé.",
            source="fallback",
            error="Lead not found"
        )

    lead_context = {
        "name": f"{lead.first_name} {lead.last_name}",
        "email": lead.email,
        "phone": lead.phone,
        "program": lead.program,
        "score": lead.score,
        "score_breakdown": lead.score_breakdown,
        "status": lead.status,
        "budget": float(lead.budget) if lead.budget else 0,
        "french_level": lead.french_level,
        "english_level": lead.english_level,
        "motivation": lead.motivation,
        "study_objectives": lead.study_objectives,
        "financing_capacity": lead.financing_capacity,
    }

    prompts = {
        "summarize_lead": f"""Résume le profil de ce lead en 3-4 phrases concises pour un conseiller:
{lead_context}""",

        "suggest_approach": f"""Suggère une approche commerciale pour ce lead.
Considère son profil, son score ({lead.score}/100) et ses motivations.
Profile: {lead_context}
Donne 3 points d'action concrets.""",

        "draft_email": f"""Rédige un email de premier contact professionnel pour ce lead.
L'email doit être:
- Personnel (utiliser le prénom)
- Mentionner son programme d'intérêt
- Proposer un rendez-vous
- Court et engageant

Profil: Prénom: {lead.first_name}, Programme: {lead.program}
Motivation: {lead.motivation[:200] if lead.motivation else 'Non spécifiée'}""",

        "explain_score": f"""Explique le score commercial de ce lead ({lead.score}/100) de manière simple.
Détail du score: {lead.score_breakdown}
Budget: {float(lead.budget) if lead.budget else 0} €
Capacité de financement: {lead.financing_capacity}
Niveau de français: {lead.french_level}
Niveau d'anglais: {lead.english_level}

Explique quels facteurs influencent positivement et négativement ce score.""",
    }

    prompt = prompts.get(payload.prompt_type, "")

    messages = [ChatMessage(role="user", content=prompt)]

    system = (
        "Tu es un assistant CRM expert en orientation universitaire. "
        "Réponds de manière concise et professionnelle en français."
    )
    response = chat_with_ai(messages=messages, system_prompt=system)

    return QuickPromptResponse(
        result=response.message,
        source=response.source,
        error=response.error
    )
