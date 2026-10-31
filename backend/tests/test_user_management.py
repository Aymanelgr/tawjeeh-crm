from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.api.routers import users as users_router
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.schemas.user import PasswordReset, UserCreate, UserRead, UserUpdate
from app.services.keycloak_admin import KeycloakAdmin, KeycloakAdminError


def current(username="admin", role="admin", subject="admin-id"):
    return CurrentUser(username=username, subject=subject, email=f"{username}@example.com", roles={role})


def user_record(**changes):
    values = {
        "id": "user-1",
        "username": "advisor",
        "email": "advisor@example.com",
        "first_name": "Sales",
        "last_name": "Advisor",
        "display_name": "Sales Advisor",
        "enabled": True,
        "email_verified": True,
        "roles": ["sales_agent"],
        "required_actions": ["UPDATE_PASSWORD"],
        "created_at": 1,
    }
    values.update(changes)
    return UserRead(**values)


class FakeIdentity:
    def __init__(self):
        self.user = user_record()
        self.created = None
        self.updated = None
        self.reset = None
        self.profile_update = None
        self.password_change = None

    def get_user(self, _user_id):
        return self.user

    def update_own_profile(self, user_id, payload):
        self.profile_update = (user_id, payload)
        return self.user

    def change_own_password(self, user_id, username, current_password, new_password):
        self.password_change = (user_id, username, current_password, new_password)
        return self.user

    def list_users(self):
        return [self.user]

    def create_user(self, payload):
        self.created = payload
        return self.user

    def update_user(self, user_id, payload, *, actor_subject):
        self.updated = (user_id, payload, actor_subject)
        return self.user

    def reset_password(self, user_id, password):
        self.reset = (user_id, password)
        return self.user


def test_admin_user_api_and_role_policy(client, monkeypatch):
    fake = FakeIdentity()
    app.dependency_overrides[get_current_user] = lambda: current()
    app.dependency_overrides[users_router.identity_service] = lambda: fake
    monkeypatch.setattr(users_router, "sync_agents_from_keycloak", lambda: 1)

    roles = client.get("/api/v1/users/roles")
    assert roles.status_code == 200
    assert [item["name"] for item in roles.json()] == ["admin", "manager", "sales_agent"]
    assert client.get("/api/v1/users").json()[0]["username"] == "advisor"

    payload = {
        "username": "new.advisor",
        "email": "new@example.com",
        "first_name": "New",
        "last_name": "Advisor",
        "role": "sales_agent",
        "initial_password": "StrongPassword42",
    }
    created = client.post("/api/v1/users", json=payload)
    assert created.status_code == 201, created.text
    assert fake.created.role == "sales_agent"

    updated = client.patch("/api/v1/users/user-1", json={"role": "manager", "enabled": True})
    assert updated.status_code == 200
    assert fake.updated[2] == "admin-id"

    reset = client.post(
        "/api/v1/users/user-1/reset-password",
        json={"temporary_password": "AnotherStrong42"},
    )
    assert reset.status_code == 200
    assert fake.reset == ("user-1", "AnotherStrong42")

    assert client.post("/api/v1/users", json={**payload, "initial_password": "short"}).status_code == 422
    assert client.post("/api/v1/users", json={**payload, "role": "owner"}).status_code == 422

    app.dependency_overrides[get_current_user] = lambda: current("manager", "manager", "manager-id")
    assert client.get("/api/v1/users").status_code == 403
    assert client.post("/api/v1/users", json=payload).status_code == 403


def test_last_admin_and_self_protection():
    identity = object.__new__(KeycloakAdmin)
    admin = user_record(
        id="admin-id",
        username="admin",
        display_name="Administrator",
        roles=["admin"],
        required_actions=[],
    )
    identity.get_user = lambda _user_id: admin
    identity.list_users = lambda: [admin]

    with pytest.raises(KeycloakAdminError, match="own administrator"):
        identity.update_user(
            "admin-id",
            UserUpdate(role="manager"),
            actor_subject="admin-id",
        )

    with pytest.raises(KeycloakAdminError, match="last active administrator"):
        identity.update_user(
            "admin-id",
            UserUpdate(enabled=False),
            actor_subject="different-admin",
        )


def test_created_and_reset_passwords_are_temporary(monkeypatch):
    identity = object.__new__(KeycloakAdmin)
    calls = []

    def request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        return SimpleNamespace(headers={"Location": "http://keycloak/admin/realms/tawjeeh/users/new-id"})

    identity._request = request
    identity._set_role = lambda user_id, role: calls.append(("ROLE", user_id, role))
    identity.get_user = lambda _user_id: user_record(id="new-id", username="new.user")
    payload = UserCreate(
        username="new.user",
        email="new@example.com",
        first_name="New",
        last_name="User",
        role="sales_agent",
        initial_password="StrongPassword42",
    )
    identity.create_user(payload)
    create_payload = calls[0][2]["payload"]
    password_payload = next(call[2]["payload"] for call in calls if call[1].endswith("reset-password"))
    assert create_payload["requiredActions"] == ["UPDATE_PASSWORD"]
    assert password_payload["temporary"] is True

    calls.clear()
    identity.reset_password("new-id", PasswordReset(temporary_password="OtherPassword42").temporary_password)
    assert calls[0][2]["payload"]["temporary"] is True

def test_application_user_lookup_requires_an_application_role():

    identity = object.__new__(KeycloakAdmin)

    response = SimpleNamespace(json=lambda: [{"id": "user-1", "username": "advisor", "enabled": True}])

    identity._request = lambda *_args, **_kwargs: response

    identity._application_roles = lambda _user_id: ["sales_agent"]



    found = identity.find_application_user("advisor")



    assert found is not None

    assert found.username == "advisor"

    assert found.roles == ["sales_agent"]

@pytest.mark.parametrize("role", ["admin", "manager", "sales_agent"])

def test_every_role_can_manage_only_its_own_profile_and_password(client, role):

    fake = FakeIdentity()

    app.dependency_overrides[get_current_user] = lambda: current(role=role, subject="own-user-id")

    app.dependency_overrides[users_router.identity_service] = lambda: fake



    profile = client.get("/api/v1/users/me")

    assert profile.status_code == 200

    assert profile.json()["username"] == "advisor"



    updated = client.patch(

        "/api/v1/users/me",

        json={"first_name": "Updated", "last_name": "Advisor", "email": "updated@example.com"},

    )

    assert updated.status_code == 200, updated.text

    assert fake.profile_update[0] == "own-user-id"



    password = client.post(

        "/api/v1/users/me/password",

        json={"current_password": "CurrentPassword42", "new_password": "NewStrongPassword42"},

    )

    assert password.status_code == 200, password.text

    assert fake.password_change == (

        "own-user-id", "admin", "CurrentPassword42", "NewStrongPassword42"

    )



    weak = client.post(

        "/api/v1/users/me/password",

        json={"current_password": "CurrentPassword42", "new_password": "too-short"},

    )

    assert weak.status_code == 422
