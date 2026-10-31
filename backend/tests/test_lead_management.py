from app.api.routers import leads as leads_router
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import Agent, Lead


def test_manager_can_sort_update_and_reassign_leads(client, db_session, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        username="manager",
        subject="manager-id",
        email="manager@example.com",
        roles={"manager"},
    )
    monkeypatch.setattr(leads_router, "enqueue_recommendation", lambda lead_id: f"job-{lead_id}")
    db_session.add_all(
        [
            Agent(username="agent1", display_name="Agent One", active=True),
            Agent(username="agent2", display_name="Agent Two", active=True),
            Lead(
                first_name="Low",
                last_name="Score",
                phone="0600000001",
                email="low@example.com",
                score=20,
            ),
            Lead(
                first_name="High",
                last_name="Score",
                phone="0600000002",
                email="high@example.com",
                score=90,
            ),
        ]
    )
    db_session.commit()

    response = client.get("/api/v1/leads?sort_by=score&sort_order=asc")
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["score"] for item in items] == [20, 90]

    lead_id = items[0]["id"]
    update = client.patch(
        f"/api/v1/leads/{lead_id}",
        json={
            "program": "Master cybersécurité",
            "academic_score": 17,
            "budget": 18000,
            "french_level": "B2",
            "english_level": "B1",
            "languages": ["Arabe", "Français"],
            "certificates": ["TCF"],
            "assigned_agent_username": "agent2",
        },
    )
    assert update.status_code == 200, update.text
    body = update.json()
    assert body["assigned_agent_username"] == "agent2"
    assert body["program"] == "Master cybersécurité"
    assert body["score"] > 20
    assert body["recommendation_status"] == "pending"

    app.dependency_overrides[get_current_user] = lambda: CurrentUser(

        username="admin",

        subject="admin-id",

        email="admin@example.com",

        roles={"admin"},

    )

    admin_assignment = client.patch(

        f"/api/v1/leads/{lead_id}", json={"assigned_agent_username": "agent1"}

    )

    assert admin_assignment.status_code == 200

    assert admin_assignment.json()["assigned_agent_username"] == "agent1"
