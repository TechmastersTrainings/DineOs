import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.redis_client import get_redis_client

_memory_buckets: dict[str, deque[float]] = defaultdict(deque)
_memory_lock = threading.Lock()


def reset_in_memory_rate_limits() -> None:
    """Clear in-memory fallback buckets (used in tests)."""
    with _memory_lock:
        _memory_buckets.clear()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_redis_limit(key: str, limit: int, window_seconds: int) -> bool | None:
    """Attempt sliding-window limit in Redis. Returns None if Redis is unavailable."""
    try:
        client = get_redis_client()
        now_ms = int(time.time() * 1000)
        window_start_ms = now_ms - (window_seconds * 1000)
        pipe = client.pipeline()
        pipe.zremrangebyscore(key, 0, window_start_ms)
        pipe.zadd(key, {f"{now_ms}-{time.monotonic_ns()}": now_ms})
        pipe.zcard(key)
        pipe.expire(key, window_seconds + 5)
        results = pipe.execute()
        count = int(results[2])
        return count <= limit
    except Exception:
        return None


def _check_memory_limit(key: str, limit: int, window_seconds: int) -> bool:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _memory_lock:
        bucket = _memory_buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def enforce_rate_limit(
    request: Request,
    *,
    scope: str,
    limit: int | None = None,
    window_seconds: int = 60,
    identifier: str | None = None,
) -> None:
    """Enforce a per-IP/identifier rate limit using Redis with in-memory fallback."""
    effective_limit = limit or settings.auth_rate_limit_per_minute
    subject = identifier or _client_ip(request)
    key = f"dineos:rl:{scope}:{subject}"

    allowed = _check_redis_limit(key, effective_limit, window_seconds)
    if allowed is None:
        allowed = _check_memory_limit(key, effective_limit, window_seconds)

    if not allowed:
        raise AppError(
            message="Too many requests. Please wait a moment and try again.",
            status_code=429,
            code="RATE_LIMITED",
        )
