from __future__ import annotations

import logging
import threading
from typing import Any

from redis import ConnectionError as RedisConnectionError
from redis import Redis
from rq import Queue

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_redis_instance: Redis | None = None
_redis_lock = threading.Lock()
_queue_instance: Queue | None = None
_queue_lock = threading.Lock()


def get_redis() -> Redis:
    """Get Redis connection with automatic reconnection on failure."""
    global _redis_instance

    with _redis_lock:
        if _redis_instance is not None:
            try:
                _redis_instance.ping()
                return _redis_instance
            except (RedisConnectionError, ConnectionError):
                logger.warning("Redis connection lost, attempting to reconnect...")
                _redis_instance = None

        settings = get_settings()
        _redis_instance = Redis.from_url(
            settings.redis_url,
            decode_responses=False,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30,
        )
        logger.info("Redis connection established")
        return _redis_instance


def get_ai_queue() -> Queue:
    """Get the AI job queue with connection health check."""
    global _queue_instance

    with _queue_lock:
        redis = get_redis()
        if _queue_instance is None or _queue_instance.connection != redis:
            settings = get_settings()
            _queue_instance = Queue(
                "ai",
                connection=redis,
                default_timeout=settings.ai_timeout_seconds + 60
            )
        return _queue_instance


def enqueue_recommendation(lead_id: str) -> str:
    """Enqueue a recommendation job for the given lead."""
    settings = get_settings()
    queue = get_ai_queue()
    job = queue.enqueue(
        "app.jobs.generate_recommendations",
        lead_id,
        job_timeout=settings.ai_timeout_seconds + 60,
    )
    return job.id


def check_redis_health() -> dict[str, Any]:
    """Check Redis connection health and return status info."""
    try:
        redis = get_redis()
        info = redis.info("server")
        queue = get_ai_queue()

        return {
            "status": "healthy",
            "connected": True,
            "redis_version": info.get("redis_version"),
            "uptime_seconds": info.get("uptime_in_seconds"),
            "queue_length": len(queue),
            "queue_name": queue.name,
        }
    except (RedisConnectionError, ConnectionError) as exc:
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(exc),
        }
    except Exception as exc:
        return {
            "status": "error",
            "connected": False,
            "error": str(exc),
        }


def reset_connections() -> None:
    """Reset all cached connections (useful for testing or recovery)."""
    global _redis_instance, _queue_instance

    with _redis_lock:
        if _redis_instance:
            try:
                _redis_instance.close()
            except Exception:
                pass
            _redis_instance = None

    with _queue_lock:
        _queue_instance = None

    logger.info("Redis connections reset")
