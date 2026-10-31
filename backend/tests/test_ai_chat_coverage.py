from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from app.api.routers import chat as chat_router
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import Agent, Lead, Product, Purchase
from app.services import ai, rate_limit
from app.services import queue as queue_service
from app.services.ai import AIStatus, ChatMessage, ChatResponse


def ai_settings(**overrides):
    values = dict(
        ai_enabled=True,
        ai_model="llama-3.2-3b-instruct",
        lm_studio_api_token="token",
        lm_studio_base_url="http://lm/v1",
        ai_timeout_seconds=5,
        ai_reasoning_effort="low",
        ai_max_recommendations=2,
        redis_url="redis://localhost:6379/15",
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "http://lm/v1/models")
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=httpx.Response(self.status_code, request=request),
            )


class FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.posted = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def get(self, *_args, **_kwargs):
        if self.error:
            raise self.error
        return self.response

    def post(self, url, headers, json):
        if self.error:
            raise self.error
        self.posted = {"url": url, "headers": headers, "json": json}
        return self.response


def as_user(username="admin", roles=None):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username=username,
        subject=f"{username}-id",
        email=f"{username}@example.com",
        roles=set(roles or ["admin"]),
    )


def test_check_ai_health_paths(monkeypatch):
    monkeypatch.setattr(ai, "get_settings", lambda: ai_settings(ai_enabled=False))
    disabled = ai.check_ai_health()
    assert disabled.status == "disabled"

    monkeypatch.setattr(ai, "get_settings", lambda: ai_settings())
    ready = FakeResponse(payload={"data": [{"id": "llama-3.2-3b-instruct"}]})
    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(response=ready))
    assert ai.check_ai_health().status == "ready"

    missing = FakeResponse(payload={"data": [{"id": "other"}]})
    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(response=missing))
    assert ai.check_ai_health().status == "model_not_loaded"

    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(response=FakeResponse(401)))
    assert ai.check_ai_health().status == "auth_failed"

    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(response=FakeResponse(429)))
    assert ai.check_ai_health().status == "rate_limited"

    request = httpx.Request("GET", "http://lm/v1/models")
    monkeypatch.setattr(
        ai.httpx,
        "Client",
        lambda **_k: FakeClient(error=httpx.ConnectError("down", request=request)),
    )
    assert ai.check_ai_health().status == "connection_failed"

    monkeypatch.setattr(
        ai.httpx,
        "Client",
        lambda **_k: FakeClient(error=httpx.TimeoutException("slow")),
    )
    assert ai.check_ai_health().status == "timeout"

    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(error=RuntimeError("boom")))
    assert ai.check_ai_health().status == "error"


def test_chat_with_ai_paths(monkeypatch):
    monkeypatch.setattr(ai, "get_settings", lambda: ai_settings(ai_enabled=False))
    disabled = ai.chat_with_ai([ChatMessage(role="user", content="hi")])
    assert disabled.source == "fallback"

    monkeypatch.setattr(ai, "get_settings", lambda: ai_settings())
    response = FakeResponse(
        payload={"choices": [{"message": {"content": "Hello"}}], "usage": {"total_tokens": 4}}
    )
    client = FakeClient(response=response)
    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: client)
    ok = ai.chat_with_ai(
        [ChatMessage(role="user", content="hi")],
        context={"total_leads": 2},
        conversation_id="c1",
    )
    assert ok.source == "ai"
    assert ok.message == "Hello"
    assert "http://lm/v1" in client.posted["url"]

    request = httpx.Request("POST", "http://lm/v1/chat/completions")
    monkeypatch.setattr(
        ai.httpx,
        "Client",
        lambda **_k: FakeClient(error=httpx.ConnectError("down", request=request)),
    )
    assert ai.chat_with_ai([ChatMessage(role="user", content="hi")]).source == "fallback"

    monkeypatch.setattr(
        ai.httpx,
        "Client",
        lambda **_k: FakeClient(error=httpx.TimeoutException("slow")),
    )
    timed_out = ai.chat_with_ai([ChatMessage(role="user", content="hi")])
    assert timed_out.source == "fallback"
    assert timed_out.error == "Timeout"

    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: FakeClient(error=RuntimeError("boom")))
    failed = ai.chat_with_ai([ChatMessage(role="user", content="hi")])
    assert failed.error == "boom"


def test_message_text_and_catalog_match():
    assert ai._message_text({"content": "plain"}) == "plain"
    assert "hello" in ai._message_text({"content": ["hello", {"text": "world"}]})
    assert ai._message_text({"content": None}) == ""
    product = Product(id="p1", name="Orientation", category="X", description="", price=Decimal("1"))
    by_id = {"p1": product}
    by_name = {"orientation": product}
    assert ai._match_catalog_product({"product_id": "p1"}, by_id, by_name) is product
    matched = ai._match_catalog_product({"product_name": "Orientation"}, by_id, by_name)
    assert matched is product
    assert ai._match_catalog_product({}, by_id, by_name) is None


def test_llama_recommendation_matches_name(monkeypatch):
    product = Product(
        id="p1",
        name="Scholarship Review",
        category="Funding",
        description="Help",
        price=Decimal("1900"),
    )
    settings = ai_settings(lm_studio_api_token="")
    monkeypatch.setattr(ai, "get_settings", lambda: settings)
    payload = {
        "choices": [
            {
                "message": {
                    "content": [
                        {
                            "text": (
                                '{"recommendations":[{"product_name":"Scholarship Review",'
                                '"confidence":0.8,"justification":"Budget fit"}]}'
                            )
                        }
                    ]
                }
            }
        ]
    }
    client = FakeClient(response=FakeResponse(payload=payload))
    monkeypatch.setattr(ai.httpx, "Client", lambda **_k: client)
    lead = SimpleNamespace(
        program="Canada",
        academic_score=16,
        budget=Decimal("5000"),
        financing_capacity="Limited",
        financing_source="scholarship",
        french_level="B1",
        english_level="B2",
        certificates=[],
        languages=["English"],
        motivation="Need funding",
        study_objectives="Study in Canada",
        open_answers={},
        score=70,
    )
    suggestions, source, _raw = ai.recommend_products(lead, [product])
    assert source == "ai"
    assert suggestions[0].product_id == "p1"
    assert "reasoning_effort" not in client.posted["json"]


def test_recommend_no_fallback_raises(monkeypatch):
    monkeypatch.setattr(ai, "get_settings", lambda: ai_settings(ai_enabled=False))
    lead = SimpleNamespace(
        budget=Decimal("0"),
        program="",
        motivation="",
        study_objectives="",
    )
    with pytest.raises(RuntimeError):
        ai.recommend_products(lead, [], allow_fallback=False)


def test_queue_health_reconnect_and_reset(monkeypatch):
    queue_service.reset_connections()

    class FakeRedis:
        def __init__(self, fail_first=False):
            self.closed = False
            self.fail_first = fail_first

        def ping(self):
            if self.fail_first:
                self.fail_first = False
                raise ConnectionError("lost")
            return True

        def info(self, _section):
            return {"redis_version": "7", "uptime_in_seconds": 10}

        def close(self):
            self.closed = True

    def from_url(*_args, **_kwargs):
        return FakeRedis()

    class FakeQueue:
        def __init__(self, name, connection, default_timeout):
            self.name = name
            self.connection = connection
            self.default_timeout = default_timeout

        def __len__(self):
            return 2

        def enqueue(self, *_args, **_kwargs):
            return SimpleNamespace(id="job-1")

    monkeypatch.setattr(queue_service, "get_settings", lambda: ai_settings())
    monkeypatch.setattr(queue_service.Redis, "from_url", from_url)
    monkeypatch.setattr(queue_service, "Queue", FakeQueue)

    first = queue_service.get_redis()
    queue_service._redis_instance = FakeRedis(fail_first=True)
    second = queue_service.get_redis()
    assert second is not first
    assert queue_service.check_redis_health()["status"] == "healthy"
    assert queue_service.enqueue_recommendation("lead-1") == "job-1"

    monkeypatch.setattr(queue_service, "get_redis", lambda: (_ for _ in ()).throw(ConnectionError("down")))
    assert queue_service.check_redis_health()["status"] == "unhealthy"
    monkeypatch.setattr(queue_service, "get_redis", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert queue_service.check_redis_health()["status"] == "error"

    queue_service._redis_instance = FakeRedis()
    queue_service.reset_connections()
    assert queue_service._redis_instance is None


def test_chat_rate_limit_and_status():
    class Redis:
        def __init__(self, value=0, fail=False):
            self.value = value
            self.fail = fail

        def incr(self, _key):
            if self.fail:
                raise ConnectionError("down")
            self.value += 1
            return self.value

        def expire(self, _key, _seconds):
            return True

        def get(self, _key):
            if self.fail:
                raise ConnectionError("down")
            return self.value

    request = SimpleNamespace(headers={"x-forwarded-for": "203.0.113.9"}, client=None)
    rate_limit.enforce_chat_rate_limit(request, Redis())
    status = rate_limit.get_rate_limit_status(request, Redis(value=3), rate_limit.RateLimitType.AI_CHAT)
    assert status["remaining"] == 17
    broken = rate_limit.get_rate_limit_status(
        request,
        Redis(fail=True),
        rate_limit.RateLimitType.GENERAL,
    )
    assert broken["remaining"] == 60
    with pytest.raises(HTTPException):
        busy = Redis(value=20)
        busy.incr = lambda _key: 21
        rate_limit.enforce_chat_rate_limit(request, busy)


def test_chat_router_health_message_and_quick(client, db_session, monkeypatch):
    as_user()
    agent = Agent(username="agent1", display_name="Agent One", active=True)
    product = Product(
        name="Orientation",
        category="Guidance",
        description="Plan",
        price=Decimal("500"),
        active=True,
    )
    lead = Lead(
        first_name="Amina",
        last_name="Student",
        phone="0600000000",
        email="amina@example.com",
        motivation="Need a program",
        study_objectives="Study abroad",
        budget=Decimal("2000"),
        score=70,
        status="Nouveau",
    )
    db_session.add_all([agent, product, lead])
    db_session.flush()
    db_session.add(
        Purchase(
            lead_id=lead.id,
            product_id=product.id,
            amount=Decimal("10"),
            status="paid",
        )
    )
    db_session.commit()

    monkeypatch.setattr(
        chat_router,
        "check_ai_health",
        lambda: AIStatus(True, "ready", "llama-3.2-3b-instruct", ["llama-3.2-3b-instruct"]),
    )
    monkeypatch.setattr(
        chat_router,
        "check_redis_health",
        lambda: {"status": "healthy", "connected": True, "queue_length": 0},
    )
    health = client.get("/api/v1/chat/health")
    assert health.status_code == 200
    assert health.json()["ai_available"] is True

    monkeypatch.setattr(chat_router, "get_redis", lambda: object())
    monkeypatch.setattr(chat_router, "enforce_chat_rate_limit", lambda *_args: None)
    monkeypatch.setattr(
        chat_router,
        "get_rate_limit_status",
        lambda *_args: {"limit": 20, "remaining": 19, "reset_seconds": 30},
    )
    monkeypatch.setattr(
        chat_router,
        "chat_with_ai",
        lambda **_kwargs: ChatResponse("ok", "c1", 3, "llama-3.2-3b-instruct", "ai"),
    )
    posted = client.post(
        "/api/v1/chat",
        json={
            "messages": [{"role": "user", "content": "how many leads?"}],
            "include_lead_context": True,
            "lead_id": lead.id,
        },
    )
    assert posted.status_code == 200
    assert posted.json()["message"] == "ok"

    missing = client.post("/api/v1/chat/quick", json={"prompt_type": "summarize_lead", "lead_id": "missing"})
    assert missing.json()["error"] == "Lead not found"
    quick = client.post(
        "/api/v1/chat/quick",
        json={"prompt_type": "summarize_lead", "lead_id": lead.id},
    )
    assert quick.status_code == 200
    assert quick.json()["source"] == "ai"
    app.dependency_overrides.clear()
