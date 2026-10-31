from types import SimpleNamespace

from app.api.routers import public as public_router
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.models import PasswordResetRequest


class FakeRedis:
    def incr(self, _key):
        return 1

    def expire(self, _key, _seconds):
        return True


class FakeIdentity:
    def __init__(self, user):
        self.user = user
        self.lookups = []

    def find_application_user(self, username):
        self.lookups.append(username)
        return self.user


def current(role="admin"):
    return CurrentUser(
        username="admin",
        subject="admin-id",
        email="admin@example.com",
        roles={role},
    )


def application_user():
    return SimpleNamespace(
        id="kc-user-1",
        username="advisor",
        email="advisor@example.com",
        enabled=True,
    )


def test_password_help_is_generic_and_deduplicated(client, db_session, monkeypatch):
    identity = FakeIdentity(application_user())
    monkeypatch.setattr(public_router, "get_redis", lambda: FakeRedis())
    monkeypatch.setattr(public_router, "get_keycloak_admin", lambda: identity)

    first = client.post("/api/v1/public/password-help", json={"username": " advisor "})
    second = client.post("/api/v1/public/password-help", json={"username": "advisor"})

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json() == second.json()
    assert "administrator has been notified" in first.json()["message"]
    requests = db_session.query(PasswordResetRequest).all()
    assert len(requests) == 1
    assert requests[0].keycloak_user_id == "kc-user-1"
    assert identity.lookups == ["advisor", "advisor"]

    identity.user = None
    unknown = client.post("/api/v1/public/password-help", json={"username": "unknown"})
    assert unknown.status_code == 202
    assert unknown.json() == first.json()
    assert db_session.query(PasswordResetRequest).count() == 1


def test_only_admin_can_review_and_resolve_password_requests(client, db_session):
    password_request = PasswordResetRequest(
        keycloak_user_id="kc-user-1",
        username="advisor",
        email="advisor@example.com",
    )
    db_session.add(password_request)
    db_session.commit()

    app.dependency_overrides[get_current_user] = lambda: current("manager")
    assert client.get("/api/v1/password-reset-requests?status=pending").status_code == 403

    app.dependency_overrides[get_current_user] = lambda: current("admin")
    listing = client.get("/api/v1/password-reset-requests?status=pending")
    assert listing.status_code == 200
    assert listing.json()[0]["username"] == "advisor"

    resolved = client.patch(
        f"/api/v1/password-reset-requests/{password_request.id}",
        json={"status": "completed"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "completed"
    assert resolved.json()["resolved_by"] == "admin"
    assert resolved.json()["resolved_at"] is not None

    repeated = client.patch(
        f"/api/v1/password-reset-requests/{password_request.id}",
        json={"status": "dismissed"},
    )
    assert repeated.status_code == 409
