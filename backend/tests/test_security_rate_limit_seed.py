from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import seed
from app.core import security
from app.models import ApplicationSettings, AssignmentState
from app.services import rate_limit


def test_security_token_validation_and_roles(monkeypatch):
    settings = SimpleNamespace(
        keycloak_jwks_url="http://kc/certs",
        keycloak_issuer="http://kc/issuer",
        keycloak_client_id="web",
        access_token_leeway_seconds=0,
    )
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    monkeypatch.setattr(
        security,
        "jwks_client",
        lambda: SimpleNamespace(get_signing_key_from_jwt=lambda _token: SimpleNamespace(key="key")),
    )
    payload = {
        "sub": "123",
        "preferred_username": "manager",
        "email": "m@example.com",
        "azp": "web",
        "realm_access": {"roles": ["manager"]},
    }
    monkeypatch.setattr(security.jwt, "decode", lambda *args, **kwargs: payload)
    user = security.get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials="token"))
    assert user.username == "manager"
    assert security.require_roles("manager")(user).subject == "123"
    with pytest.raises(HTTPException) as denied:
        security.require_roles("admin")(user)
    assert denied.value.status_code == 403

    payload["azp"] = "other"
    payload["aud"] = ["unrelated"]
    with pytest.raises(HTTPException) as wrong_client:
        security.get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials="token"))
    assert wrong_client.value.status_code == 401

    payload["azp"] = "web"
    payload.pop("sub")
    with pytest.raises(HTTPException) as missing_subject:
        security.get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials="token"))
    assert missing_subject.value.status_code == 401

    monkeypatch.setattr(security.jwt, "decode", lambda *args, **kwargs: (_ for _ in ()).throw(ValueError("bad")))
    with pytest.raises(HTTPException) as invalid:
        security.get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials="bad"))
    assert invalid.value.status_code == 401


def test_rate_limit_threshold_forwarded_ip_and_redis_failure(monkeypatch):
    monkeypatch.setattr(rate_limit, "get_settings", lambda: SimpleNamespace(public_rate_limit_per_minute=2))

    class Redis:
        def __init__(self):
            self.value = 0
            self.keys = []

        def incr(self, key):
            self.keys.append(key)
            self.value += 1
            return self.value

        def expire(self, _key, _seconds):
            return True

    request = SimpleNamespace(headers={"x-real-ip": "10.0.0.1", "x-forwarded-for": "203.0.113.1"}, client=None)
    redis = Redis()
    rate_limit.enforce_public_rate_limit(request, redis)
    rate_limit.enforce_public_rate_limit(request, redis)
    with pytest.raises(HTTPException) as limited:
        rate_limit.enforce_public_rate_limit(request, redis)
    assert limited.value.status_code == 429
    assert "10.0.0.1" in redis.keys[0]

    class BrokenRedis:
        def incr(self, _key):
            raise ConnectionError("down")

    request = SimpleNamespace(headers={}, client=SimpleNamespace(host="127.0.0.1"))
    rate_limit.enforce_public_rate_limit(request, BrokenRedis())


def test_seed_is_idempotent(db_session, monkeypatch):
    class SessionContext:
        def __call__(self):
            return self

        def __enter__(self):
            return db_session

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(seed, "SessionLocal", SessionContext())
    seed.seed()
    seed.seed()
    assert db_session.query(AssignmentState).count() == 1
    assert db_session.query(ApplicationSettings).count() == 1
