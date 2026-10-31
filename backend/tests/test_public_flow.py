from app.api.routers import public as public_router
from app.models import Agent, AssignmentState, LandingPage


class FakeRedis:
    def incr(self, _key):
        return 1

    def expire(self, _key, _seconds):
        return True


def test_public_landing_and_submission(client, db_session, monkeypatch):
    landing = LandingPage(
        name="Test campaign",
        slug="test-campaign",
        title="Test title",
        subtitle="Test subtitle",
        active=True,
        published=True,
        form_config={"version": 1},
    )
    db_session.add_all(
        [
            landing,
            Agent(username="agent1", display_name="Agent One", active=True),
            Agent(username="agent2", display_name="Agent Two", active=True),
            AssignmentState(id=1),
        ]
    )
    db_session.commit()

    monkeypatch.setattr(public_router, "get_redis", lambda: FakeRedis())
    monkeypatch.setattr(public_router, "enqueue_recommendation", lambda lead_id: f"job-{lead_id}")

    landing_response = client.get("/api/v1/public/landing-pages/test-campaign")
    assert landing_response.status_code == 200
    assert landing_response.json()["title"] == "Test title"

    payload = {
        "first_name": "Zakaria",
        "last_name": "Student",
        "phone": "0600000000",
        "email": "zakaria@example.com",
        "city": "Oujda",
        "program": "Computer Science",
        "academic_score": 16,
        "budget": 12000,
        "financing_capacity": "bonne",
        "financing_source": "famille",
        "french_level": "B2",
        "english_level": "B1",
        "certificates": [],
        "languages": ["Arabic", "French"],
        "motivation": "Je souhaite commencer mes candidatures cette année.",
        "study_objectives": "Master en France",
        "open_answers": {"intent": "contactez-moi rapidement"},
        "consent_given": True,
    }
    response = client.post("/api/v1/public/landing-pages/test-campaign/submit", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["assigned_agent_username"] == "agent1"
    assert 0 <= body["score"] <= 100
