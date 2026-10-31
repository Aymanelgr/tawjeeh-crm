from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.schemas.user import ApplicationRole, SelfProfileUpdate, UserCreate, UserRead, UserUpdate

APPLICATION_ROLES: tuple[ApplicationRole, ...] = ("admin", "manager", "sales_agent")
ROLE_DESCRIPTIONS: dict[ApplicationRole, str] = {
    "admin": "Full workspace, identity, configuration and data administration",
    "manager": "Reporting, lead assignment, campaign and catalog management",
    "sales_agent": "Assigned lead follow-up, recommendations and sales processing",
}


class KeycloakAdminError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class KeycloakAdmin:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.keycloak_admin or not settings.keycloak_admin_password:
            raise KeycloakAdminError(503, "Identity administration is not configured")
        self.base_url = settings.keycloak_internal_url.rstrip("/")
        self.realm = settings.keycloak_realm
        self.client_id = settings.keycloak_client_id
        self.admin_username = settings.keycloak_admin
        self.admin_password = settings.keycloak_admin_password
        self._access_token: str | None = None

    def _token(self) -> str:
        if self._access_token:
            return self._access_token
        try:
            response = httpx.post(
                f"{self.base_url}/realms/master/protocol/openid-connect/token",
                data={
                    "client_id": "admin-cli",
                    "username": self.admin_username,
                    "password": self.admin_password,
                    "grant_type": "password",
                },
                timeout=15,
            )
            response.raise_for_status()
            self._access_token = response.json()["access_token"]
            return self._access_token
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise KeycloakAdminError(503, "Identity provider is unavailable") from exc

    def _request(
        self,
        method: str,
        path: str,
        *,
        expected: Iterable[int] = (200,),
        payload: Any = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        try:
            response = httpx.request(
                method,
                f"{self.base_url}/admin/realms/{quote(self.realm)}{path}",
                headers={"Authorization": f"Bearer {self._token()}", "Accept": "application/json"},
                json=payload,
                params=params,
                timeout=20,
            )
        except httpx.HTTPError as exc:
            raise KeycloakAdminError(503, "Identity provider is unavailable") from exc
        if response.status_code not in set(expected):
            detail = "Identity operation failed"
            try:
                body = response.json()
                detail = body.get("errorMessage") or body.get("error") or detail
            except ValueError:
                pass
            status_code = 409 if response.status_code == 409 else 404 if response.status_code == 404 else 502
            raise KeycloakAdminError(status_code, detail)
        return response

    def _role(self, role: ApplicationRole) -> dict[str, Any]:
        return self._request("GET", f"/roles/{quote(role)}").json()

    def _members(self, role: ApplicationRole) -> list[dict[str, Any]]:
        return self._request("GET", f"/roles/{quote(role)}/users", params={"max": 500}).json()

    def _application_roles(self, user_id: str) -> list[ApplicationRole]:
        mappings = self._request("GET", f"/users/{quote(user_id)}/role-mappings/realm").json()
        names = {item.get("name") for item in mappings}
        return [role for role in APPLICATION_ROLES if role in names]

    def _set_role(self, user_id: str, role: ApplicationRole) -> None:
        current = self._application_roles(user_id)
        remove = [self._role(name) for name in current if name != role]
        if remove:
            self._request(
                "DELETE",
                f"/users/{quote(user_id)}/role-mappings/realm",
                expected=(204,),
                payload=remove,
            )
        if role not in current:
            self._request(
                "POST",
                f"/users/{quote(user_id)}/role-mappings/realm",
                expected=(204,),
                payload=[self._role(role)],
            )

    @staticmethod
    def _read(user: dict[str, Any], roles: list[ApplicationRole]) -> UserRead:
        first_name = (user.get("firstName") or "").strip()
        last_name = (user.get("lastName") or "").strip()
        display_name = " ".join(part for part in (first_name, last_name) if part) or user.get("username", "")
        return UserRead(
            id=user["id"],
            username=user.get("username", ""),
            email=user.get("email", ""),
            first_name=first_name,
            last_name=last_name,
            display_name=display_name,
            enabled=user.get("enabled", True),
            email_verified=user.get("emailVerified", False),
            roles=roles,
            required_actions=user.get("requiredActions") or [],
            created_at=user.get("createdTimestamp"),
        )

    def list_users(self) -> list[UserRead]:
        users = self._request(
            "GET",
            "/users",
            params={"max": 500, "briefRepresentation": "false"},
        ).json()
        roles_by_user: dict[str, list[ApplicationRole]] = {}
        for role in APPLICATION_ROLES:
            for user in self._members(role):
                roles_by_user.setdefault(user["id"], []).append(role)
        result = [self._read(user, roles_by_user[user["id"]]) for user in users if user["id"] in roles_by_user]
        return sorted(result, key=lambda user: (not user.enabled, user.display_name.lower(), user.username.lower()))

    def get_user(self, user_id: str) -> UserRead:
        user = self._request("GET", f"/users/{quote(user_id)}").json()
        return self._read(user, self._application_roles(user_id))

    def find_application_user(self, username: str) -> UserRead | None:
        matches = self._request(
            "GET",
            "/users",
            params={"username": username, "exact": "true", "briefRepresentation": "false"},
        ).json()
        for user in matches:
            roles = self._application_roles(user["id"])
            if roles:
                return self._read(user, roles)
        return None

    def create_user(self, payload: UserCreate) -> UserRead:
        response = self._request(
            "POST",
            "/users",
            expected=(201,),
            payload={
                "username": payload.username,
                "email": str(payload.email),
                "firstName": payload.first_name,
                "lastName": payload.last_name,
                "enabled": True,
                "emailVerified": True,
                "requiredActions": ["UPDATE_PASSWORD"],
            },
        )
        location = response.headers.get("Location", "")
        user_id = location.rstrip("/").split("/")[-1]
        if not user_id:
            matches = self._request(
                "GET",
                "/users",
                params={"username": payload.username, "exact": "true"},
            ).json()
            if not matches:
                raise KeycloakAdminError(502, "Created user could not be resolved")
            user_id = matches[0]["id"]
        try:
            self._request(
                "PUT",
                f"/users/{quote(user_id)}/reset-password",
                expected=(204,),
                payload={"type": "password", "temporary": True, "value": payload.initial_password},
            )
            self._set_role(user_id, payload.role)
        except KeycloakAdminError:
            self._request("DELETE", f"/users/{quote(user_id)}", expected=(204,))
            raise
        return self.get_user(user_id)

    def update_user(self, user_id: str, payload: UserUpdate, *, actor_subject: str) -> UserRead:
        existing = self.get_user(user_id)
        changes = payload.model_dump(exclude_unset=True)
        next_role = changes.get("role") or (existing.roles[0] if existing.roles else None)
        next_enabled = changes.get("enabled", existing.enabled)
        is_self = user_id == actor_subject
        if is_self and (next_enabled is False or next_role != "admin"):
            raise KeycloakAdminError(400, "You cannot disable or remove your own administrator access")
        if "admin" in existing.roles and (next_enabled is False or next_role != "admin"):
            enabled_admins = [user for user in self.list_users() if user.enabled and "admin" in user.roles]
            if len(enabled_admins) <= 1:
                raise KeycloakAdminError(400, "The last active administrator cannot be disabled or demoted")

        representation = self._request("GET", f"/users/{quote(user_id)}").json()
        field_map = {"email": "email", "first_name": "firstName", "last_name": "lastName", "enabled": "enabled"}
        for source, target in field_map.items():
            if source in changes:
                representation[target] = str(changes[source]) if source == "email" else changes[source]
        self._request("PUT", f"/users/{quote(user_id)}", expected=(204,), payload=representation)
        if next_role:
            self._set_role(user_id, next_role)
        return self.get_user(user_id)

    def update_own_profile(self, user_id: str, payload: SelfProfileUpdate) -> UserRead:
        representation = self._request("GET", f"/users/{quote(user_id)}").json()
        representation["email"] = str(payload.email)
        representation["firstName"] = payload.first_name
        representation["lastName"] = payload.last_name
        representation["emailVerified"] = True
        self._request("PUT", f"/users/{quote(user_id)}", expected=(204,), payload=representation)
        return self.get_user(user_id)

    def change_own_password(
        self, user_id: str, username: str, current_password: str, new_password: str
    ) -> UserRead:
        try:
            response = httpx.post(
                f"{self.base_url}/realms/{quote(self.realm)}/protocol/openid-connect/token",
                data={
                    "client_id": self.client_id,
                    "username": username,
                    "password": current_password,
                    "grant_type": "password",
                },
                timeout=15,
            )
        except httpx.HTTPError as exc:
            raise KeycloakAdminError(503, "Identity provider is unavailable") from exc
        if response.status_code != 200:
            raise KeycloakAdminError(400, "Current password is incorrect")
        self._request(
            "PUT",
            f"/users/{quote(user_id)}/reset-password",
            expected=(204,),
            payload={"type": "password", "temporary": False, "value": new_password},
        )
        return self.get_user(user_id)

    def reset_password(self, user_id: str, temporary_password: str) -> UserRead:
        self._request(
            "PUT",
            f"/users/{quote(user_id)}/reset-password",
            expected=(204,),
            payload={"type": "password", "temporary": True, "value": temporary_password},
        )
        return self.get_user(user_id)


def get_keycloak_admin() -> KeycloakAdmin:
    return KeycloakAdmin()
