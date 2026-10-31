from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "Tawjeeh CRM"
    app_env: str = "development"
    log_level: str = "INFO"
    public_url: str = "http://127.0.0.1:3000"
    secret_key: str = "development-only-change-me"
    database_url: str = "sqlite:///./tawjeeh.db"
    redis_url: str = "redis://localhost:6379/0"

    keycloak_internal_url: str = "http://localhost:8080/auth"
    keycloak_public_url: str = "http://localhost:3000/auth"
    keycloak_realm: str = "tawjeeh"
    keycloak_client_id: str = "tawjeeh-web"
    keycloak_admin: str = ""
    keycloak_admin_password: str = ""
    access_token_leeway_seconds: int = 30

    public_rate_limit_per_minute: int = 30
    max_upload_mb: int = 8
    allowed_image_types: str = "image/jpeg,image/png,image/webp,image/gif"
    upload_dir: Path = Path("/data/uploads")

    ai_enabled: bool = True
    lm_studio_base_url: str = "http://host.docker.internal:1234/v1"
    lm_studio_api_token: str = ""
    ai_model: str = "llama-3.2-3b-instruct"
    ai_timeout_seconds: int = 180
    ai_reasoning_effort: str = "low"
    ai_max_recommendations: int = 3

    @property
    def allowed_image_type_set(self) -> set[str]:
        return {item.strip() for item in self.allowed_image_types.split(",") if item.strip()}

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.keycloak_public_url.rstrip('/')}/realms/{self.keycloak_realm}"

    @property
    def keycloak_jwks_url(self) -> str:
        return f"{self.keycloak_internal_url.rstrip('/')}/realms/{self.keycloak_realm}/protocol/openid-connect/certs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
