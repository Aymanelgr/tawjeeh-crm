from decimal import Decimal

from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import Lead, Product, Purchase


def as_user(username: str, roles: set[str]) -> None:
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username=username,
        subject=f"{username}-id",
        email=f"{username}@example.com",
        roles=roles,
    )


def test_public_metadata_and_admin_settings(client):
    metadata = client.get("/api/v1/metadata")
    assert metadata.status_code == 200
    assert metadata.json()["currency_code"] == "MAD"
    assert metadata.json()["lead_statuses"]
    assert sum(metadata.json()["score_weights"].values()) == 100

    as_user("manager", {"manager"})
    assert client.get("/api/v1/settings").status_code == 403

    as_user("admin", {"admin"})
    updated = client.patch(
        "/api/v1/settings",
        json={
            "organization_name": "North Star Guidance",
            "currency_code": "eur",
            "timezone": "Europe/Paris",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["organization_name"] == "North Star Guidance"
    assert updated.json()["currency_code"] == "EUR"
    assert client.get("/api/v1/metadata").json()["timezone"] == "Europe/Paris"


def test_purchase_lifecycle_update(client, db_session):
    product = Product(
        name="Advisory package",
        category="Guidance",
        description="Structured plan",
        price=Decimal("750"),
        active=True,
    )
    lead = Lead(
        first_name="Amina",
        last_name="Student",
        phone="0600000000",
        email="amina@example.com",
        assigned_agent_username="agent1",
        status="Nouveau",
    )
    db_session.add_all([product, lead])
    db_session.flush()
    purchase = Purchase(
        lead_id=lead.id,
        product_id=product.id,
        amount=Decimal("750"),
        status="pending",
    )
    db_session.add(purchase)
    db_session.commit()

    as_user("agent1", {"sales_agent"})
    response = client.patch(
        f"/api/v1/leads/{lead.id}/purchases/{purchase.id}",
        json={"status": "paid"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["product_name"] == "Advisory package"
    assert response.json()["status"] == "paid"
    assert db_session.get(Lead, lead.id).status == "Client"

    missing = client.patch(
        f"/api/v1/leads/{lead.id}/purchases/missing",
        json={"status": "refunded"},
    )
    assert missing.status_code == 404
