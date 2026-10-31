from __future__ import annotations

import time
from enum import Enum
from typing import NamedTuple

from fastapi import HTTPException, Request, status
from redis import Redis

from app.core.config import get_settings


class RateLimitType(Enum):
    """Different rate limit buckets for different endpoint types."""
    PUBLIC_SUBMISSION = "submission"  # Lead submissions
    PASSWORD_HELP = "password"  # Password reset requests
    AI_CHAT = "chat"  # AI chat requests
    GENERAL = "general"  # General API requests


class RateLimitConfig(NamedTuple):
    """Configuration for a rate limit bucket."""
    requests_per_minute: int
    error_message: str


# Rate limit configurations per type
RATE_LIMITS: dict[RateLimitType, RateLimitConfig] = {
    RateLimitType.PUBLIC_SUBMISSION: RateLimitConfig(
        requests_per_minute=30,
        error_message="Too many submissions; please wait a moment before trying again"
    ),
    RateLimitType.PASSWORD_HELP: RateLimitConfig(
        requests_per_minute=5,
        error_message="Too many password help requests; please wait a few minutes"
    ),
    RateLimitType.AI_CHAT: RateLimitConfig(
        requests_per_minute=20,
        error_message="Too many chat requests; please slow down"
    ),
    RateLimitType.GENERAL: RateLimitConfig(
        requests_per_minute=60,
        error_message="Too many requests; please try again later"
    ),
}


def _get_client_ip(request: Request) -> str:
    """Extract the client IP from request headers."""
    real_ip = request.headers.get("x-real-ip", "").strip()
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = real_ip or (forwarded.split(",")[0].strip() if forwarded else "")
    if not ip:
        ip = request.client.host if request.client else "unknown"
    return ip


def enforce_rate_limit(
    request: Request,
    redis: Redis,
    limit_type: RateLimitType = RateLimitType.GENERAL,
    custom_limit: int | None = None,
) -> None:
    """
    Enforce rate limiting with separate buckets per endpoint type.

    Args:
        request: The FastAPI request object
        redis: Redis connection
        limit_type: Type of rate limit to apply
        custom_limit: Override the default limit for this type
    """
    config = RATE_LIMITS.get(limit_type, RATE_LIMITS[RateLimitType.GENERAL])
    limit = custom_limit if custom_limit is not None else config.requests_per_minute

    ip = _get_client_ip(request)
    minute = int(time.time() // 60)
    key = f"rate:{limit_type.value}:{ip}:{minute}"

    try:
        count = redis.incr(key)
        if count == 1:
            redis.expire(key, 70)  # 70 seconds to handle edge cases
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=config.error_message,
            )
    except HTTPException:
        raise
    except Exception:
        # Keep endpoints available during a brief Redis outage
        # Log this in production for monitoring
        return


def enforce_public_rate_limit(request: Request, redis: Redis) -> None:
    """Legacy function for backward compatibility."""
    settings = get_settings()
    enforce_rate_limit(
        request,
        redis,
        limit_type=RateLimitType.PUBLIC_SUBMISSION,
        custom_limit=settings.public_rate_limit_per_minute
    )


def enforce_password_rate_limit(request: Request, redis: Redis) -> None:
    """Rate limit for password help requests."""
    enforce_rate_limit(request, redis, limit_type=RateLimitType.PASSWORD_HELP)


def enforce_chat_rate_limit(request: Request, redis: Redis) -> None:
    """Rate limit for AI chat requests."""
    enforce_rate_limit(request, redis, limit_type=RateLimitType.AI_CHAT)


def get_rate_limit_status(request: Request, redis: Redis, limit_type: RateLimitType) -> dict:
    """Get current rate limit status for a client."""
    config = RATE_LIMITS.get(limit_type, RATE_LIMITS[RateLimitType.GENERAL])
    ip = _get_client_ip(request)
    minute = int(time.time() // 60)
    key = f"rate:{limit_type.value}:{ip}:{minute}"

    try:
        current = int(redis.get(key) or 0)
        remaining = max(0, config.requests_per_minute - current)
        return {
            "limit": config.requests_per_minute,
            "remaining": remaining,
            "reset_seconds": 60 - (int(time.time()) % 60),
        }
    except Exception:
        return {
            "limit": config.requests_per_minute,
            "remaining": config.requests_per_minute,
            "reset_seconds": 60,
        }
