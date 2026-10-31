from decimal import Decimal
from types import SimpleNamespace

from app.api.routers import health, system
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import LandingPage, Lead, Product, Purchase, Recommendation


def manager_user():
    return CurrentUser(username="manager", subject="m", email=None, roles={"manager"})


def admin_user():
    return CurrentUser(username="admin", subject="a", email=None, roles={"admin"})


def test_dashboard_summary(client, db_session):
    app.dependency_overrides[get_current_user] = manager_user
    landing = LandingPage(name="Campaign", slug="campaign", title="Title", active=True, published=True)
    product = Product(name="Coaching", category="Coaching", description="", price=Decimal("1000"), active=True)
    lead1 = Lead(first_name="A", last_name="One", phone="1" * 6, email="a@example.com", status="Nouveau", score=40)
    lead2 = Lead(first_name="B", last_name="Two", phone="2" * 6, email="b@example.com", status="Client", score=80)
    lead1.source_landing_page = landing
    db_session.add_all([landing, product, lead1, lead2])
    db_session.flush()
    db_session.add_all(
        [
            Purchase(lead_id=lead2.id, product_id=product.id, amount=Decimal("1000"), status="paid"),
            Recommendation(
                lead_id=lead1.id,
                product_id=product.id,
                product_name=product.name,
                rank=1,
                confidence=0.9,
                justification="Fit",
                source="rules",
                prompt_version="v1",
            ),
        ]
    )
    db_session.commit()

    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_leads"] == 2
    assert body["new_leads"] == 1
    assert body["average_score"] == 60
    assert body["conversion_rate"] == 50
    assert body["most_sold_products"][0]["name"] == "Coaching"
    assert body["most_recommended_products"][0]["count"] == 1


def test_health_ready_success_and_degraded(client, monkeypatch):
    class RedisOK:
        def ping(self):
            return True

    monkeypatch.setattr(health, "get_redis", lambda: RedisOK())
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"] == {"database": "ok", "redis": "ok"}

    class RedisDown:
        def ping(self):
            raise ConnectionError("down")

    monkeypatch.setattr(health, "get_redis", lambda: RedisDown())
    degraded = client.get("/api/v1/health/ready")
    assert degraded.status_code == 503
    assert degraded.json()["status"] == "degraded"
    assert degraded.json()["checks"]["redis"].startswith("error:")


def test_system_info_ai_ready_disabled_and_unreachable(client, monkeypatch):
    app.dependency_overrides[get_current_user] = admin_user

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": [{"id": "llama-3.2-3b-instruct"}]}

    settings = SimpleNamespace(
        app_name="Tawjeeh CRM",
        app_env="test",
        ai_enabled=True,
        lm_studio_api_token="token",
        lm_studio_base_url="http://lm/v1",
        ai_model="llama-3.2-3b-instruct",
        keycloak_realm="tawjeeh",
        keycloak_client_id="web",
    )
    monkeypatch.setattr(system, "get_settings", lambda: settings)
    monkeypatch.setattr(system.httpx, "get", lambda *args, **kwargs: Response())
    ready = client.get("/api/v1/system/info")
    assert ready.status_code == 200
    assert ready.json()["ai"]["status"] == "ready"

    settings.ai_model = "other"
    not_loaded = client.get("/api/v1/system/info")
    assert not_loaded.json()["ai"]["status"] == "reachable_model_not_loaded"

    monkeypatch.setattr(system.httpx, "get", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("down")))
    unreachable = client.get("/api/v1/system/info")
    assert unreachable.json()["ai"]["status"] == "unreachable_fallback_active"

    settings.ai_enabled = False
    disabled = client.get("/api/v1/system/info")
    assert disabled.json()["ai"]["status"] == "disabled"
