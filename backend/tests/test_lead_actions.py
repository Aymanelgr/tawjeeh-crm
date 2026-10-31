from decimal import Decimal

from app.api.routers import leads as leads_router
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import Agent, Lead, Product


def as_user(username, roles):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username=username, subject=f"{username}-id", email=f"{username}@example.com", roles=set(roles)
    )


def create_data(db_session):
    agents = [
        Agent(username="agent1", display_name="Agent One", active=True),
        Agent(username="agent2", display_name="Agent Two", active=False),
    ]
    product = Product(name="Orientation", category="Guidance", description="Plan", price=Decimal("500"), active=True)
    lead = Lead(
        first_name="Amina",
        last_name="Student",
        phone="0600000000",
        email="amina@example.com",
        city="Oujda",
        assigned_agent_username="agent1",
        score=45,
        status="Nouveau",
    )
    db_session.add_all([*agents, product, lead])
    db_session.commit()
    return lead, product


def test_lead_filters_actions_queue_and_purchases(client, db_session, monkeypatch):
    lead, product = create_data(db_session)
    as_user("manager", {"manager"})

    listed = client.get("/api/v1/leads?search=amina&status=Nouveau&min_score=40&sort_by=last_name&sort_order=asc")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert client.get("/api/v1/leads?sort_by=invalid").status_code == 422
    assert client.get("/api/v1/leads/missing").status_code == 404

    inactive = client.patch(f"/api/v1/leads/{lead.id}", json={"assigned_agent_username": "agent2"})
    assert inactive.status_code == 422

    monkeypatch.setattr(leads_router, "enqueue_recommendation", lambda lead_id: f"job-{lead_id}")
    note = client.post(f"/api/v1/leads/{lead.id}/notes", json={"content": "Call tomorrow"})
    assert note.status_code == 201
    assert note.json()["author_username"] == "manager"
    assert client.post("/api/v1/leads/missing/notes", json={"content": "x"}).status_code == 404

    monkeypatch.setattr(
        leads_router,
        "generate_recommendations",
        lambda lead_id, allow_fallback=False: {"status": "completed", "source": "ai", "count": 1, "lead_id": lead_id},
    )
    recalc = client.post(f"/api/v1/leads/{lead.id}/recalculate")
    assert recalc.status_code == 200
    assert recalc.json()["recommendation_status"] == "pending"
    generated = client.post(f"/api/v1/leads/{lead.id}/recommend")
    assert generated.status_code == 200
    assert generated.json()["id"] == lead.id

    monkeypatch.setattr(
        leads_router,
        "generate_recommendations",
        lambda _lead_id, allow_fallback=False: (_ for _ in ()).throw(RuntimeError("lm studio")),
    )
    unavailable = client.post(f"/api/v1/leads/{lead.id}/recommend")
    assert unavailable.status_code == 503

    missing = client.post(
        f"/api/v1/leads/{lead.id}/purchases",
        json={"product_id": "missing", "amount": 10},
    )
    assert missing.status_code == 404
    invalid = client.post(
        f"/api/v1/leads/{lead.id}/purchases",
        json={"product_id": product.id, "amount": 0},
    )
    assert invalid.status_code == 422
    pending = client.post(
        f"/api/v1/leads/{lead.id}/purchases",
        json={"product_id": product.id, "amount": 100, "status": "pending"},
    )
    assert pending.status_code == 201
    assert db_session.get(Lead, lead.id).status == "Nouveau"
    paid = client.post(
        f"/api/v1/leads/{lead.id}/purchases",
        json={"product_id": product.id, "amount": 500, "status": "paid"},
    )
    assert paid.status_code == 201
    assert db_session.get(Lead, lead.id).status == "Client"


def test_sales_agent_access_and_reassignment_restrictions(client, db_session):
    lead, _ = create_data(db_session)
    as_user("agent2", {"sales_agent"})
    assert client.get(f"/api/v1/leads/{lead.id}").status_code == 403
    assert client.patch(f"/api/v1/leads/{lead.id}", json={"status": "Contacté"}).status_code == 403

    as_user("agent1", {"sales_agent"})
    assert client.get(f"/api/v1/leads/{lead.id}").status_code == 200
    own = client.get("/api/v1/leads")
    assert own.status_code == 200
    assert own.json()["total"] == 1
    assert client.patch(f"/api/v1/leads/{lead.id}", json={"assigned_agent_username": "agent2"}).status_code == 403
    status_update = client.patch(f"/api/v1/leads/{lead.id}", json={"status": "Contacté"})
    assert status_update.status_code == 200
    assert status_update.json()["status"] == "Contacté"
