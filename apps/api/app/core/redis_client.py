import redis

from app.core.config import settings


def get_redis_client() -> redis.Redis:
    """Create a short-timeout Redis client configured from settings."""
    return redis.Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


def check_redis_health() -> tuple[bool, str]:
    """Verify Redis connectivity without leaking connection strings."""
    try:
        client = get_redis_client()
        client.ping()
        return True, "connected"
    except Exception:
        return False, "unreachable"
