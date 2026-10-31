import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app import jobs
from app.models import Lead, Product, Recommendation
from app.services import ai
from app.services.ai import SuggestedProduct


def full_lead(**overrides):
    values = dict(
        id="lead-1",
        program="Cybersécurité",
        academic_score=16,
        budget=Decimal("5000"),
        financing_capacity="bonne",
        financing_source="famille",
        french_level="B2",
        english_level="B1",
        certificates=[],
        languages=["Français"],
        motivation="Admission cette année",
        study_objectives="Master en France",
        open_answers={"intent": "contact rapidement"},
        score=75,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_extract_json_and_ai_model_success(monkeypatch):
    assert ai._extract_json('```json\n{"recommendations": []}\n```') == {"recommendations": []}
    assert ai._extract_json('prefix {"recommendations": []} suffix') == {"recommendations": []}
    with pytest.raises(json.JSONDecodeError):
        ai._extract_json("not-json")

    product = Product(id="p1", name="Orientation", category="Orientation", description="Plan", price=Decimal("1000"))
    settings = SimpleNamespace(
        ai_enabled=True,
        ai_max_recommendations=3,
        lm_studio_api_token="secret",
        ai_model="openai/gpt-oss-20b",
        ai_timeout_seconds=5,
        ai_reasoning_effort="low",
        lm_studio_base_url="http://lm/v1",
    )
    monkeypatch.setattr(ai, "get_settings", lambda: settings)

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"recommendations":['
                                '{"product_id":"p1","confidence":1.7,"justification":"Excellent fit"},'
                                '{"product_id":"unknown"}]}'
                            )
                        }
                    }
                ]
            }

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, url, headers, json):
            assert url.endswith("/chat/completions")
            assert headers["Authorization"] == "Bearer secret"
            assert json["model"] == "openai/gpt-oss-20b"
            assert json["reasoning_effort"] == "low"
            return Response()

    monkeypatch.setattr(ai.httpx, "Client", Client)
    suggestions, source, raw = ai.recommend_products(full_lead(), [product])
    assert source == "ai"
    assert raw["choices"]
    assert len(suggestions) == 1
    assert suggestions[0].confidence == 1.0


def test_ai_invalid_model_output_falls_back(monkeypatch):
    product = Product(id="p1", name="Orientation", category="Orientation", description="Plan", price=Decimal("1000"))
    settings = SimpleNamespace(
        ai_enabled=True,
        ai_max_recommendations=1,
        lm_studio_api_token="",
        ai_model="openai/gpt-oss-20b",
        ai_timeout_seconds=5,
        ai_reasoning_effort="low",
        lm_studio_base_url="http://lm/v1",
    )
    monkeypatch.setattr(ai, "get_settings", lambda: settings)

    class BrokenClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            raise RuntimeError("offline")

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(ai.httpx, "Client", BrokenClient)
    suggestions, source, raw = ai.recommend_products(full_lead(), [product])
    assert source == "rules-fallback"
    assert suggestions[0].product_id == "p1"
    assert "offline" in raw["error"]


def test_recommendation_job_missing_success_and_failure(db_session, monkeypatch):
    class SessionContext:
        def __call__(self):
            return self

        def __enter__(self):
            return db_session

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(jobs, "SessionLocal", SessionContext())
    monkeypatch.setattr(jobs, "get_settings", lambda: SimpleNamespace(ai_model="openai/gpt-oss-20b"))
    assert jobs.generate_recommendations("missing")["status"] == "missing"

    product = Product(
        name="Orientation",
        category="Orientation",
        description="Plan",
        price=Decimal("1000"),
        active=True,
    )
    lead = Lead(first_name="A", last_name="B", phone="060000", email="a@b.test", recommendation_status="pending")
    db_session.add_all([product, lead])
    db_session.commit()

    monkeypatch.setattr(
        jobs,
        "recommend_products",
        lambda _lead, _products, allow_fallback=True: (
            [SuggestedProduct(product.id, product.name, 0.8, "Fit")],
            "ai",
            {"ok": True},
        ),
    )
    result = jobs.generate_recommendations(lead.id)
    assert result == {"status": "completed", "source": "ai", "count": 1, "lead_id": lead.id}
    assert db_session.get(Lead, lead.id).recommendation_status == "completed"
    assert db_session.query(Recommendation).filter_by(lead_id=lead.id).count() == 1

    monkeypatch.setattr(
        jobs,
        "recommend_products",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    with pytest.raises(RuntimeError):
        jobs.generate_recommendations(lead.id)
    assert db_session.get(Lead, lead.id).recommendation_status == "failed"
