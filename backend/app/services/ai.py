from __future__ import annotations

import json
import logging
import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

import httpx

from app.core.config import get_settings
from app.models import Lead, Product

logger = logging.getLogger(__name__)
PROMPT_VERSION = "tawjeeh-recommendation-v2"
CHAT_VERSION = "tawjeeh-chat-v1"


class AIErrorType(Enum):
    CONNECTION_ERROR = "connection_error"
    TIMEOUT_ERROR = "timeout_error"
    AUTH_ERROR = "auth_error"
    MODEL_NOT_LOADED = "model_not_loaded"
    INVALID_RESPONSE = "invalid_response"
    RATE_LIMITED = "rate_limited"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class AIStatus:
    available: bool
    status: str
    model: str | None
    available_models: list[str]
    error_type: AIErrorType | None = None
    error_message: str | None = None
    latency_ms: float | None = None


@dataclass(slots=True)
class SuggestedProduct:
    product_id: str | None
    product_name: str
    confidence: float
    justification: str


@dataclass
class ChatMessage:
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class ChatResponse:
    message: str
    conversation_id: str | None
    tokens_used: int | None
    model: str
    source: str  # "ai" or "fallback"
    error: str | None = None


def check_ai_health() -> AIStatus:
    """Check if the AI service is available and responding."""
    settings = get_settings()

    if not settings.ai_enabled:
        return AIStatus(
            available=False,
            status="disabled",
            model=settings.ai_model,
            available_models=[],
            error_type=None,
            error_message="AI is disabled in configuration"
        )

    headers = {}
    if settings.lm_studio_api_token:
        headers["Authorization"] = f"Bearer {settings.lm_studio_api_token}"

    start_time = datetime.now(UTC)
    try:
        with httpx.Client(timeout=10) as client:
            response = client.get(
                f"{settings.lm_studio_base_url.rstrip('/')}/models",
                headers=headers,
            )
            latency_ms = (datetime.now(UTC) - start_time).total_seconds() * 1000

            if response.status_code == 401:
                return AIStatus(
                    available=False,
                    status="auth_failed",
                    model=settings.ai_model,
                    available_models=[],
                    error_type=AIErrorType.AUTH_ERROR,
                    error_message="Authentication failed - check API token",
                    latency_ms=latency_ms
                )

            if response.status_code == 429:
                return AIStatus(
                    available=False,
                    status="rate_limited",
                    model=settings.ai_model,
                    available_models=[],
                    error_type=AIErrorType.RATE_LIMITED,
                    error_message="Rate limited by AI service",
                    latency_ms=latency_ms
                )

            response.raise_for_status()
            data = response.json()
            models = [item.get("id", "") for item in data.get("data", [])]

            if settings.ai_model in models:
                return AIStatus(
                    available=True,
                    status="ready",
                    model=settings.ai_model,
                    available_models=models,
                    latency_ms=latency_ms
                )
            else:
                return AIStatus(
                    available=False,
                    status="model_not_loaded",
                    model=settings.ai_model,
                    available_models=models,
                    error_type=AIErrorType.MODEL_NOT_LOADED,
                    error_message=f"Model '{settings.ai_model}' not loaded. Available: {', '.join(models) or 'none'}",
                    latency_ms=latency_ms
                )

    except httpx.ConnectError:
        return AIStatus(
            available=False,
            status="connection_failed",
            model=settings.ai_model,
            available_models=[],
            error_type=AIErrorType.CONNECTION_ERROR,
            error_message=f"Cannot connect to LM Studio at {settings.lm_studio_base_url}. "
            "Ensure the service is running and accessible."
        )
    except httpx.TimeoutException:
        return AIStatus(
            available=False,
            status="timeout",
            model=settings.ai_model,
            available_models=[],
            error_type=AIErrorType.TIMEOUT_ERROR,
            error_message="Connection to AI service timed out"
        )
    except Exception as exc:
        logger.exception("Unexpected error checking AI health")
        return AIStatus(
            available=False,
            status="error",
            model=settings.ai_model,
            available_models=[],
            error_type=AIErrorType.UNKNOWN,
            error_message=str(exc)
        )


def chat_with_ai(
    messages: list[ChatMessage],
    system_prompt: str | None = None,
    conversation_id: str | None = None,
    context: dict[str, Any] | None = None
) -> ChatResponse:
    """
    Send a chat message to the AI and get a response.
    Supports multi-turn conversations with context.
    """
    settings = get_settings()

    if not settings.ai_enabled:
        return ChatResponse(
            message="L'assistant IA n'est pas activé. Veuillez contacter l'administrateur.",
            conversation_id=conversation_id,
            tokens_used=None,
            model="none",
            source="fallback",
            error="AI disabled"
        )

    # Build the messages for the API
    api_messages = []

    # System prompt for the CRM assistant (bilingual: responds in user's language)
    default_system = (
        "You are the AI assistant for Tawjeeh CRM, a lead management system "
        "for university guidance.\n\n"
        "You help advisors to:\n"
        "- Understand student profiles and lead data\n"
        "- Recommend suitable services\n"
        "- Answer questions about the guidance process\n"
        "- Provide professional advice\n"
        "- Answer questions about app statistics (leads, users, sales, products)\n\n"
        "You have access to REAL-TIME APP DATA in the context below. Use this data "
        "to answer questions about the current state of the CRM (number of leads, "
        "users, sales, revenue, etc.).\n\n"
        "CRITICAL LANGUAGE RULE: You MUST detect the language of the user's message "
        "and respond in THAT SAME LANGUAGE. Examples:\n"
        "- User writes 'hello' or 'how many' -> respond in ENGLISH\n"
        "- User writes 'bonjour' or 'combien' -> respond in FRENCH\n"
        "- User writes 'مرحبا' -> respond in ARABIC\n"
        "NEVER default to French. Match the user's language exactly.\n\n"
        "Be concise, professional and helpful. Use the real data from the context "
        "when answering questions about the app."
    )

    api_messages.append({
        "role": "system",
        "content": system_prompt or default_system
    })

    # Add context if provided
    if context:
        context_str = f"\n\nCurrent context:\n{json.dumps(context, ensure_ascii=False, indent=2)}"
        api_messages[0]["content"] += context_str

    # Add conversation history
    for msg in messages:
        api_messages.append({
            "role": msg.role,
            "content": msg.content
        })

    headers = {"Content-Type": "application/json"}
    if settings.lm_studio_api_token:
        headers["Authorization"] = f"Bearer {settings.lm_studio_api_token}"

    request_payload = {
        "model": settings.ai_model,
        "messages": api_messages,
        "temperature": 0.7,
        "max_tokens": 2000,
    }

    try:
        with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
            response = client.post(
                f"{settings.lm_studio_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=request_payload,
            )
            response.raise_for_status()
            raw = response.json()

        content = raw["choices"][0]["message"]["content"]
        tokens = raw.get("usage", {}).get("total_tokens")

        return ChatResponse(
            message=content,
            conversation_id=conversation_id,
            tokens_used=tokens,
            model=settings.ai_model,
            source="ai"
        )

    except httpx.ConnectError as exc:
        logger.warning("AI chat connection failed: %s", exc)
        return ChatResponse(
            message="Je suis temporairement indisponible. Le service IA n'est pas accessible. "
            "Veuillez réessayer plus tard ou contacter l'administrateur.",
            conversation_id=conversation_id,
            tokens_used=None,
            model=settings.ai_model,
            source="fallback",
            error=f"Connection error: {exc}"
        )
    except httpx.TimeoutException:
        logger.warning("AI chat request timed out")
        return ChatResponse(
            message="La requête a pris trop de temps. Veuillez réessayer avec une question plus courte.",
            conversation_id=conversation_id,
            tokens_used=None,
            model=settings.ai_model,
            source="fallback",
            error="Timeout"
        )
    except Exception as exc:
        logger.exception("AI chat failed")
        return ChatResponse(
            message="Une erreur s'est produite. Veuillez réessayer.",
            conversation_id=conversation_id,
            tokens_used=None,
            model=settings.ai_model,
            source="fallback",
            error=str(exc)
        )


def _fallback(lead: Lead, products: list[Product], limit: int) -> list[SuggestedProduct]:
    budget = float(Decimal(str(lead.budget or 0)))
    profile = f"{lead.program} {lead.motivation} {lead.study_objectives}".lower()
    ranked: list[tuple[float, Product, str]] = []
    for product in products:
        score = 0.35
        reasons: list[str] = []
        price = float(product.price or 0)
        if budget <= 0 or price <= budget:
            score += 0.25
            reasons.append("compatible avec le budget déclaré")
        category_words = set(product.category.lower().split()) | set(product.name.lower().split())
        matches = [word for word in category_words if len(word) > 3 and word in profile]
        if matches:
            score += min(0.3, len(matches) * 0.1)
            reasons.append("correspond aux objectifs exprimés")
        if "orientation" in product.name.lower():
            score += 0.05
        reason = ", ".join(reasons) or "service général pertinent pour structurer le projet étudiant"
        ranked.append((min(score, 0.95), product, reason.capitalize() + "."))
    ranked.sort(key=lambda item: (-item[0], float(item[1].price)))
    return [
        SuggestedProduct(product_id=p.id, product_name=p.name, confidence=round(score, 2), justification=reason)
        for score, p, reason in ranked[:limit]
    ]


def _extract_json(content: str) -> dict[str, Any]:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE | re.DOTALL)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or ""))
        return "\n".join(part for part in parts if part)
    return str(content or "")


def _match_catalog_product(
    item: dict[str, Any],
    by_id: dict[str, Product],
    by_name: dict[str, Product],
) -> Product | None:
    raw_id = str(item.get("product_id") or "").strip()
    raw_name = str(item.get("product_name") or item.get("name") or "").strip().lower()
    return by_id.get(raw_id) or by_name.get(raw_id.lower()) or by_name.get(raw_name)


def recommend_products(
    lead: Lead,
    products: list[Product],
    *,
    allow_fallback: bool = True,
) -> tuple[list[SuggestedProduct], str, dict[str, Any]]:
    settings = get_settings()
    fallback = _fallback(lead, products, settings.ai_max_recommendations)
    if not settings.ai_enabled or not products:
        if not allow_fallback:
            raise RuntimeError("AI is disabled or there are no active products")
        return fallback, "rules", {"reason": "AI disabled or no active products"}

    catalog = [
        {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "description": product.description,
            "price": float(product.price),
        }
        for product in products
    ]
    profile = {
        "academic": {"program": lead.program, "score_over_20": lead.academic_score},
        "financial": {
            "budget": float(lead.budget),
            "capacity": lead.financing_capacity,
            "source": lead.financing_source,
        },
        "languages": {
            "french": lead.french_level,
            "english": lead.english_level,
            "certificates": lead.certificates,
            "spoken": lead.languages,
        },
        "motivation": lead.motivation,
        "study_objectives": lead.study_objectives,
        "open_answers": lead.open_answers,
        "commercial_score": lead.score,
    }
    prompt = f"""
You are the recommendation component of Tawjeeh, a university-guidance CRM.
Select at most {settings.ai_max_recommendations} products from the exact catalog below.
Never invent a product. Copy product_id exactly from the catalog.
Consider academic fit, budget, language level, motivation and study objectives.
Write each justification in the same language as the student's motivation/objectives,
or English if that language is unclear. Return only valid JSON:
{{"recommendations":[{{"product_id":"...","confidence":0.0,"justification":"..."}}]}}
Confidence must be between 0 and 1.

STUDENT_PROFILE:
{json.dumps(profile, ensure_ascii=False)}

PRODUCT_CATALOG:
{json.dumps(catalog, ensure_ascii=False)}
""".strip()
    headers = {"Content-Type": "application/json"}
    if settings.lm_studio_api_token:
        headers["Authorization"] = f"Bearer {settings.lm_studio_api_token}"
    request_payload = {
        "model": settings.ai_model,
        "messages": [
            {"role": "system", "content": "Return only the requested JSON. Do not reveal private reasoning."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 1000,
    }
    if "gpt-oss" in settings.ai_model.lower():
        request_payload["reasoning_effort"] = settings.ai_reasoning_effort
    try:
        with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
            response = client.post(
                f"{settings.lm_studio_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=request_payload,
            )
            response.raise_for_status()
            raw = response.json()
        content = _message_text(raw["choices"][0]["message"])
        parsed = _extract_json(content)
        by_id = {product.id: product for product in products}
        by_name = {product.name.lower(): product for product in products}
        suggestions: list[SuggestedProduct] = []
        for item in parsed.get("recommendations", []):
            product = _match_catalog_product(item, by_id, by_name)
            if not product:
                continue
            confidence = float(item.get("confidence", 0.5))
            if not math.isfinite(confidence):
                confidence = 0.5
            confidence = max(0.0, min(confidence, 1.0))
            suggestions.append(
                SuggestedProduct(
                    product_id=product.id,
                    product_name=product.name,
                    confidence=round(confidence, 2),
                    justification=str(item.get("justification", "Recommandation adaptée au profil."))[:2000],
                )
            )
        if not suggestions:
            raise ValueError("The model did not return any valid catalog product")
        return suggestions[: settings.ai_max_recommendations], "ai", raw
    except httpx.ConnectError as exc:
        logger.warning("LM Studio connection failed - using fallback", exc_info=exc)
        if not allow_fallback:
            raise
        return fallback, "rules-fallback", {
            "error": str(exc),
            "error_type": AIErrorType.CONNECTION_ERROR.value,
            "suggestion": "Check if LM Studio is running and accessible at the configured URL"
        }
    except httpx.TimeoutException as exc:
        logger.warning("LM Studio request timed out - using fallback", exc_info=exc)
        if not allow_fallback:
            raise
        return fallback, "rules-fallback", {
            "error": str(exc),
            "error_type": AIErrorType.TIMEOUT_ERROR.value,
            "suggestion": "Consider increasing AI_TIMEOUT_SECONDS or check LM Studio performance"
        }
    except httpx.HTTPStatusError as exc:
        error_type = AIErrorType.UNKNOWN
        if exc.response.status_code == 401:
            error_type = AIErrorType.AUTH_ERROR
        elif exc.response.status_code == 429:
            error_type = AIErrorType.RATE_LIMITED
        logger.warning("LM Studio HTTP error %d - using fallback", exc.response.status_code, exc_info=exc)
        if not allow_fallback:
            raise
        return fallback, "rules-fallback", {
            "error": str(exc),
            "error_type": error_type.value,
            "status_code": exc.response.status_code
        }
    except (json.JSONDecodeError, KeyError, ValueError) as exc:
        logger.warning("LM Studio response parsing failed - using fallback", exc_info=exc)
        if not allow_fallback:
            raise
        return fallback, "rules-fallback", {
            "error": str(exc),
            "error_type": AIErrorType.INVALID_RESPONSE.value,
            "suggestion": "The AI model returned an unexpected response format"
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("LM Studio recommendation failed unexpectedly - using fallback", exc_info=exc)
        if not allow_fallback:
            raise
        return fallback, "rules-fallback", {
            "error": str(exc),
            "error_type": AIErrorType.UNKNOWN.value
        }
