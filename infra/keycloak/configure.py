#!/usr/bin/env python3
"""Idempotently configure the Tawjeeh Keycloak realm for the application."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

BASE_URL = os.environ["KEYCLOAK_URL"].rstrip("/")
ADMIN_USER = os.environ["KEYCLOAK_ADMIN"]
ADMIN_PASSWORD = os.environ["KEYCLOAK_ADMIN_PASSWORD"]
REALM = os.environ["KEYCLOAK_REALM"]
CLIENT_ID = os.environ["KEYCLOAK_CLIENT_ID"]
PUBLIC_URL = os.environ["PUBLIC_URL"].rstrip("/")
TOKEN = ""


def http(method: str, url: str, *, token: str | None = None, data: Any = None, expected=(200, 201, 204)):
    body = None if data is None else json.dumps(data).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = response.read()
            if response.status not in expected:
                raise RuntimeError(f"Unexpected HTTP {response.status}: {payload!r}")
            return json.loads(payload) if payload else None
    except urllib.error.HTTPError as exc:
        payload = exc.read().decode("utf-8", errors="replace")
        if exc.code not in expected:
            raise RuntimeError(f"{method} {url} failed: HTTP {exc.code}: {payload}") from exc
        return json.loads(payload) if payload else None


def wait_for_keycloak() -> None:
    global TOKEN
    token_url = f"{BASE_URL}/realms/master/protocol/openid-connect/token"
    for attempt in range(1, 61):
        form = urllib.parse.urlencode(
            {
                "client_id": "admin-cli",
                "username": ADMIN_USER,
                "password": ADMIN_PASSWORD,
                "grant_type": "password",
            }
        ).encode()
        req = urllib.request.Request(
            token_url,
            data=form,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                payload = json.loads(response.read())
                TOKEN = payload["access_token"]
                print("Keycloak is ready")
                return
        except Exception as exc:  # noqa: BLE001 - startup retry loop
            print(f"Waiting for Keycloak ({attempt}/60): {exc}")
            time.sleep(3)
    raise RuntimeError("Keycloak did not become ready in time")


def api(path: str) -> str:
    return f"{BASE_URL}/admin/realms{path}"


def ensure_realm() -> None:
    try:
        http("GET", api(f"/{REALM}"), token=TOKEN)
        http(
            "PUT",
            api(f"/{REALM}"),
            token=TOKEN,
            data={
                "realm": REALM,
                "enabled": True,
                "displayName": "Tawjeeh CRM",
                "loginTheme": "tawjeeh-corporate",
                "registrationAllowed": False,
                "loginWithEmailAllowed": True,
                "duplicateEmailsAllowed": False,
                "resetPasswordAllowed": False,
                "passwordPolicy": "length(12) and upperCase(1) and lowerCase(1) and digits(1)",
                "rememberMe": True,
                "verifyEmail": False,
                "bruteForceProtected": True,
                "failureFactor": 5,
                "waitIncrementSeconds": 60,
                "accessTokenLifespan": 900,
                "ssoSessionIdleTimeout": 1800,
                "ssoSessionMaxLifespan": 36000,
            },
        )
        print(f"Realm '{REALM}' updated")
    except RuntimeError as exc:
        if "HTTP 404" not in str(exc):
            raise
        http(
            "POST",
            api(""),
            token=TOKEN,
            data={
                "realm": REALM,
                "enabled": True,
                "displayName": "Tawjeeh CRM",
                "loginTheme": "tawjeeh-corporate",
                "registrationAllowed": False,
                "loginWithEmailAllowed": True,
                "duplicateEmailsAllowed": False,
                "resetPasswordAllowed": False,
                "passwordPolicy": "length(12) and upperCase(1) and lowerCase(1) and digits(1)",
                "rememberMe": True,
                "verifyEmail": False,
                "bruteForceProtected": True,
                "failureFactor": 5,
                "accessTokenLifespan": 900,
                "ssoSessionIdleTimeout": 1800,
                "ssoSessionMaxLifespan": 36000,
            },
        )
        print(f"Realm '{REALM}' created")


def ensure_role(name: str, description: str) -> dict[str, Any]:
    role_url = api(f"/{REALM}/roles/{urllib.parse.quote(name)}")
    try:
        role = http("GET", role_url, token=TOKEN)
        try:
            http("PUT", role_url, token=TOKEN, data={**role, "description": description})
        except RuntimeError as exc:
            if "HTTP 403" not in str(exc):
                raise
            print(f"Role '{name}' already exists; skipping description update")
        return http("GET", role_url, token=TOKEN)
    except RuntimeError as exc:
        if "HTTP 404" not in str(exc):
            raise
        http("POST", api(f"/{REALM}/roles"), token=TOKEN, data={"name": name, "description": description})
        print(f"Role '{name}' created")
        return http("GET", role_url, token=TOKEN)


def ensure_client() -> None:
    clients_url = api(f"/{REALM}/clients?clientId={urllib.parse.quote(CLIENT_ID)}")
    clients = http("GET", clients_url, token=TOKEN)
    representation = {
        "clientId": CLIENT_ID,
        "name": "Tawjeeh React Web",
        "description": "Public OIDC client for the Tawjeeh React frontend",
        "enabled": True,
        "publicClient": True,
        "standardFlowEnabled": True,
        "directAccessGrantsEnabled": True,
        "serviceAccountsEnabled": False,
        "protocol": "openid-connect",
        "rootUrl": PUBLIC_URL,
        "baseUrl": PUBLIC_URL,
        "adminUrl": PUBLIC_URL,
        "redirectUris": [f"{PUBLIC_URL}/*"],
        "webOrigins": [PUBLIC_URL],
        "attributes": {
            "post.logout.redirect.uris": f"{PUBLIC_URL}/*",
        },
        "defaultClientScopes": ["basic", "web-origins", "acr", "roles", "profile", "email"],
        "optionalClientScopes": ["address", "phone", "offline_access", "microprofile-jwt"],
    }
    if clients:
        client_uuid = clients[0]["id"]
        existing = http("GET", api(f"/{REALM}/clients/{client_uuid}"), token=TOKEN)
        representation["id"] = client_uuid
        merged_attributes = {**(existing.get("attributes") or {}), **representation["attributes"]}
        merged_attributes["pkce.code.challenge.method"] = ""
        representation["attributes"] = merged_attributes
        http("PUT", api(f"/{REALM}/clients/{client_uuid}"), token=TOKEN, data=representation)
        print(f"Client '{CLIENT_ID}' updated")
    else:
        http("POST", api(f"/{REALM}/clients"), token=TOKEN, data=representation)
        print(f"Client '{CLIENT_ID}' created")

    clients = http("GET", clients_url, token=TOKEN)
    if not clients:
        raise RuntimeError(f"Could not resolve client {CLIENT_ID}")
    client_uuid = clients[0]["id"]
    available_scopes = http("GET", api(f"/{REALM}/client-scopes"), token=TOKEN)
    scopes_by_name = {scope["name"]: scope for scope in available_scopes}
    assigned_scopes = http(
        "GET", api(f"/{REALM}/clients/{client_uuid}/default-client-scopes"), token=TOKEN
    )
    assigned_ids = {scope["id"] for scope in assigned_scopes}
    for scope_name in representation["defaultClientScopes"]:
        scope = scopes_by_name.get(scope_name)
        if not scope:
            raise RuntimeError(f"Required client scope {scope_name} does not exist")
        if scope["id"] not in assigned_ids:
            http(
                "PUT",
                api(f"/{REALM}/clients/{client_uuid}/default-client-scopes/{scope['id']}"),
                token=TOKEN,
                expected=(204,),
            )
            print(f"Client scope {scope_name} attached to {CLIENT_ID}")


def find_user(username: str) -> dict[str, Any] | None:
    users = http(
        "GET",
        api(f"/{REALM}/users?username={urllib.parse.quote(username)}&exact=true"),
        token=TOKEN,
    )
    return users[0] if users else None


def ensure_user(
    username: str,
    password: str,
    email: str,
    first_name: str,
    last_name: str,
    role: dict[str, Any],
) -> None:
    user = find_user(username)
    if user:
        user_id = user["id"]
        current_email = (user.get("email") or "").lower()
        if current_email.endswith(".local"):
            representation = {**user, "email": email, "emailVerified": True}
            http(
                "PUT",
                api(f"/{REALM}/users/{user_id}"),
                token=TOKEN,
                data=representation,
            )
            print(f"Legacy email for user '{username}' migrated")
    else:
        representation = {
            "username": username,
            "enabled": True,
            "firstName": first_name,
            "lastName": last_name,
            "email": email,
            "emailVerified": True,
            "requiredActions": [],
        }
        http("POST", api(f"/{REALM}/users"), token=TOKEN, data=representation)
        user = find_user(username)
        if not user:
            raise RuntimeError(f"Could not find newly created user {username}")
        user_id = user["id"]
        http(
            "PUT",
            api(f"/{REALM}/users/{user_id}/reset-password"),
            token=TOKEN,
            data={"type": "password", "temporary": False, "value": password},
        )
        print(f"User '{username}' created")

    http(
        "POST",
        api(f"/{REALM}/users/{user_id}/role-mappings/realm"),
        token=TOKEN,
        data=[{"id": role["id"], "name": role["name"]}],
    )
    print(f"User '{username}' configured with role '{role['name']}'")


def main() -> int:
    wait_for_keycloak()
    ensure_realm()
    roles = {
        "admin": ensure_role("admin", "Full application administration"),
        "manager": ensure_role("manager", "CRM management and reporting"),
        "sales_agent": ensure_role("sales_agent", "Assigned lead processing"),
    }
    ensure_client()
    users = [
        (
            os.environ["INITIAL_ADMIN_USERNAME"],
            os.environ["INITIAL_ADMIN_PASSWORD"],
            os.environ["INITIAL_ADMIN_EMAIL"],
            "Tawjeeh",
            "Administrator",
            roles["admin"],
        ),
    ]
    for user in users:
        ensure_user(*user)
    print("Keycloak configuration completed successfully")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
