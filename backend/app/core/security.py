from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import get_settings

bearer = HTTPBearer(auto_error=True)


@dataclass(slots=True)
class CurrentUser:
    username: str
    subject: str
    email: str | None
    roles: set[str]


@lru_cache
def jwks_client() -> PyJWKClient:
    return PyJWKClient(get_settings().keycloak_jwks_url, cache_jwk_set=True, lifespan=300)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> CurrentUser:
    settings = get_settings()
    token = credentials.credentials
    try:
        signing_key = jwks_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "RS384", "RS512", "PS256", "PS384", "PS512"],
            issuer=settings.keycloak_issuer,
            options={"verify_aud": False},
            leeway=settings.access_token_leeway_seconds,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token") from exc

    authorized_party = payload.get("azp")
    audiences = payload.get("aud", [])
    if isinstance(audiences, str):
        audiences = [audiences]
    if authorized_party != settings.keycloak_client_id and settings.keycloak_client_id not in audiences:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token was not issued for this application",
        )

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token is missing its user identifier",
        )

    roles = set(payload.get("realm_access", {}).get("roles", []))
    return CurrentUser(
        username=payload.get("preferred_username", subject),
        subject=subject,
        email=payload.get("email"),
        roles=roles,
    )


def require_roles(*allowed: str):
    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.roles.intersection(allowed):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return dependency
