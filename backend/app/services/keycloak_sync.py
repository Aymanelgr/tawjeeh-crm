from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Agent

logger = logging.getLogger(__name__)
SALES_AGENT_ROLE = "sales_agent"


def _admin_token(base_url: str, username: str, password: str) -> str:
    body = urllib.parse.urlencode(
        {
            "client_id": "admin-cli",
            "username": username,
            "password": password,
            "grant_type": "password",
        }
    ).encode()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/realms/master/protocol/openid-connect/token",
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        payload = json.loads(response.read())
    return payload["access_token"]


def _http_get(url: str, token: str) -> Any:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read())


def _display_name(user: dict[str, Any]) -> str:
    parts = [user.get("firstName", "").strip(), user.get("lastName", "").strip()]
    name = " ".join(part for part in parts if part)
    return name or user.get("username", "Conseiller")


def sync_agents_from_keycloak() -> int:
    settings = get_settings()
    if not settings.keycloak_admin or not settings.keycloak_admin_password:
        logger.warning("Keycloak admin credentials missing; skipping agent sync")
        return 0

    base = settings.keycloak_internal_url.rstrip("/")
    realm = settings.keycloak_realm
    try:
        token = _admin_token(base, settings.keycloak_admin, settings.keycloak_admin_password)
        users = _http_get(
            f"{base}/admin/realms/{urllib.parse.quote(realm)}/roles/{SALES_AGENT_ROLE}/users",
            token,
        )
    except urllib.error.HTTPError as exc:
        logger.warning("Keycloak agent sync failed: HTTP %s", exc.code)
        return 0
    except Exception:  # noqa: BLE001
        logger.exception("Keycloak agent sync failed")
        return 0

    synced_usernames: set[str] = set()
    with SessionLocal() as db:
        for user in users:
            if not user.get("enabled", True):
                continue
            username = user.get("username")
            if not username:
                continue
            synced_usernames.add(username)
            display_name = _display_name(user)
            agent = db.execute(select(Agent).where(Agent.username == username)).scalar_one_or_none()
            if agent:
                agent.display_name = display_name
                agent.active = True
            else:
                db.add(Agent(username=username, display_name=display_name, active=True))

        for agent in db.execute(select(Agent)).scalars():
            if agent.username not in synced_usernames:
                agent.active = False

        db.commit()

    logger.info("Synced %s sales agents from Keycloak", len(synced_usernames))
    return len(synced_usernames)
