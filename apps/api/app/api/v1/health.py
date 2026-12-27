from datetime import UTC, datetime

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.database import check_database_health
from app.core.redis_client import check_redis_health

router = APIRouter(prefix="/health", tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str


class ReadinessResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str
    checks: dict[str, str]


@router.get("", response_model=HealthResponse, summary="Liveness check")
def liveness_check() -> HealthResponse:
    """Fast liveness probe confirming the API process is running."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness check")
def readiness_check() -> JSONResponse:
    """Verify PostgreSQL and Redis connectivity without exposing credentials."""
    db_ok, db_status = check_database_health()
    redis_ok, redis_status = check_redis_health()
    overall_ok = db_ok and redis_ok

    payload = ReadinessResponse(
        status="ready" if overall_ok else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC).isoformat(),
        checks={
            "database": db_status,
            "redis": redis_status,
        },
    )
    return JSONResponse(
        status_code=200 if overall_ok else 503,
        content=payload.model_dump(),
    )
