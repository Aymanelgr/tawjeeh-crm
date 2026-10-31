from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import CurrentUser, require_roles

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info")
def system_info(_: CurrentUser = Depends(require_roles("admin"))):
    settings = get_settings()
    ai_status = "disabled"
    models: list[str] = []
    if settings.ai_enabled:
        try:
            headers = (
                {"Authorization": f"Bearer {settings.lm_studio_api_token}"}
                if settings.lm_studio_api_token
                else {}
            )
            response = httpx.get(f"{settings.lm_studio_base_url.rstrip('/')}/models", headers=headers, timeout=5)
            response.raise_for_status()
            models = [item.get("id", "") for item in response.json().get("data", [])]
            ai_status = "ready" if settings.ai_model in models else "reachable_model_not_loaded"
        except Exception:  # noqa: BLE001
            ai_status = "unreachable_fallback_active"
    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "ai": {
            "enabled": settings.ai_enabled,
            "status": ai_status,
            "model": settings.ai_model,
            "available_models": models,
        },
        "authentication": {"realm": settings.keycloak_realm, "client_id": settings.keycloak_client_id},
    }
