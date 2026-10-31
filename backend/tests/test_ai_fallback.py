from decimal import Decimal
from types import SimpleNamespace

from app.models import Product
from app.services import ai


def test_ai_disabled_returns_catalog_valid_rules(monkeypatch):
    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(ai_enabled=False, ai_max_recommendations=2),
    )
    lead = SimpleNamespace(
        budget=Decimal("5000"),
        program="Langues et admission",
        motivation="Préparer mon admission",
        study_objectives="Améliorer mon français",
    )
    products = [
        Product(id="p1", name="Cours de français", category="Langues", description="Cours", price=Decimal("3500")),
        Product(
            id="p2",
            name="Orientation universitaire",
            category="Orientation",
            description="Conseil",
            price=Decimal("1800"),
        ),
        Product(
            id="p3",
            name="Accompagnement premium",
            category="Admission",
            description="Dossier",
            price=Decimal("9000"),
        ),
    ]

    suggestions, source, raw = ai.recommend_products(lead, products)

    assert source == "rules"
    assert raw["reason"]
    assert len(suggestions) == 2
    assert {item.product_id for item in suggestions}.issubset({"p1", "p2", "p3"})
    assert all(0 <= item.confidence <= 1 for item in suggestions)
