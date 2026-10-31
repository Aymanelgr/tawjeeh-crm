from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import Agent


def as_user(username="admin", roles=None):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username=username,
        subject=f"{username}-id",
        email=f"{username}@example.com",
        roles=set(roles or {"admin"}),
    )


def test_product_crud_permissions_and_conflicts(client):
    as_user()
    payload = {
        "name": "Visa coaching",
        "category": "Coaching",
        "description": "Preparation",
        "price": 1250,
        "active": True,
    }
    response = client.post(
        "/api/v1/products",
        json={**payload, "name": "External image", "image_url": "https://tracker.test/p.png"},
    )
    assert response.status_code == 422
    created = client.post("/api/v1/products", json={**payload, "image_url": "/media/product.png"})
    assert created.status_code == 201, created.text
    product_id = created.json()["id"]

    assert client.post("/api/v1/products", json=payload).status_code == 409
    listed = client.get("/api/v1/products?active=true")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [product_id]

    updated = client.put(f"/api/v1/products/{product_id}", json={"price": 1500, "active": False})
    assert updated.status_code == 200
    assert float(updated.json()["price"]) == 1500
    assert updated.json()["active"] is False
    assert client.put("/api/v1/products/missing", json={"price": 1}).status_code == 404

    as_user("agent1", {"sales_agent"})
    assert client.get("/api/v1/products").status_code == 200
    assert client.post("/api/v1/products", json={**payload, "name": "Other"}).status_code == 403
    assert client.delete(f"/api/v1/products/{product_id}").status_code == 403

    as_user()
    assert client.delete(f"/api/v1/products/{product_id}").status_code == 204
    assert client.delete(f"/api/v1/products/{product_id}").status_code == 404


def test_landing_page_crud_duplicate_and_validation(client):
    as_user("manager", {"manager"})
    payload = {
        "name": "Autumn campaign",
        "slug": "autumn-campaign",
        "title": "Study abroad",
        "subtitle": "Personal support",
        "active": True,
        "published": True,
        "form_config": {"version": 1},
        "sections": [
            {"image_url": "/media/one.png", "alt_text": "One", "position": 1},
            {"image_url": "/media/zero.png", "alt_text": "Zero", "position": 0},
        ],
    }
    created = client.post("/api/v1/landing-pages", json=payload)
    assert created.status_code == 201, created.text
    landing_id = created.json()["id"]
    assert [section["position"] for section in created.json()["sections"]] == [0, 1]
    assert client.post("/api/v1/landing-pages", json=payload).status_code == 409

    invalid = {
        **payload,
        "name": "External",
        "slug": "external",
        "sections": [{"image_url": "https://evil.test/x.png"}],
    }
    assert client.post("/api/v1/landing-pages", json=invalid).status_code == 422

    assert client.get("/api/v1/landing-pages").status_code == 200
    assert client.get(f"/api/v1/landing-pages/{landing_id}").status_code == 200
    assert client.get("/api/v1/landing-pages/missing").status_code == 404

    update = client.put(
        f"/api/v1/landing-pages/{landing_id}",
        json={"title": "Updated campaign", "sections": [{"image_url": "/media/campaign-test.jpg", "position": 0}]},
    )
    assert update.status_code == 200
    assert update.json()["title"] == "Updated campaign"
    assert len(update.json()["sections"]) == 1
    assert client.put("/api/v1/landing-pages/missing", json={"title": "Missing"}).status_code == 404

    duplicate = client.post(f"/api/v1/landing-pages/{landing_id}/duplicate")
    assert duplicate.status_code == 201
    assert duplicate.json()["published"] is False
    assert duplicate.json()["slug"] != payload["slug"]
    assert client.post("/api/v1/landing-pages/missing/duplicate").status_code == 404

    # Managers cannot delete campaigns; administrators can.
    assert client.delete(f"/api/v1/landing-pages/{landing_id}").status_code == 403
    as_user()
    assert client.delete(f"/api/v1/landing-pages/{landing_id}").status_code == 204
    assert client.delete(f"/api/v1/landing-pages/{landing_id}").status_code == 404


def test_agent_management(client, db_session):
    db_session.add(Agent(username="agent1", display_name="Old Name", active=True))
    db_session.commit()
    agent = db_session.query(Agent).filter_by(username="agent1").one()

    as_user("manager", {"manager"})
    listed = client.get("/api/v1/agents")
    assert listed.status_code == 200
    assert listed.json()[0]["username"] == "agent1"
    # Managers can list advisors for assignment, but cannot sync/enable/disable them.
    assert client.patch(f"/api/v1/agents/{agent.id}", json={"active": False}).status_code == 403
    assert client.post("/api/v1/agents/sync").status_code == 403

    as_user()
    updated = client.patch(f"/api/v1/agents/{agent.id}", json={"active": False, "display_name": "New Name"})
    assert updated.status_code == 200
    assert updated.json()["active"] is False
    assert updated.json()["display_name"] == "New Name"
    assert client.patch("/api/v1/agents/missing", json={"active": True}).status_code == 404
    assert client.patch(f"/api/v1/agents/{agent.id}", json={"display_name": "x"}).status_code == 422
