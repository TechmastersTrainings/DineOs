import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEBUG", "false")

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


def test_liveness_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "DineOS API"
    assert "timestamp" in body


def test_security_headers_attached(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "permissions-policy" in response.headers
    assert response.headers["cache-control"] == "no-store"
    assert len(response.headers["x-request-id"]) > 0


def test_readiness_handles_unavailable_services_gracefully(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.v1.health.check_database_health", lambda: (False, "unreachable"))
    monkeypatch.setattr("app.api.v1.health.check_redis_health", lambda: (False, "unreachable"))

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"] == {"database": "unreachable", "redis": "unreachable"}


def test_readiness_returns_ready_when_dependencies_up(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.v1.health.check_database_health", lambda: (True, "connected"))
    monkeypatch.setattr("app.api.v1.health.check_redis_health", lambda: (True, "connected"))

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"] == {"database": "connected", "redis": "connected"}


def test_unknown_route_returns_structured_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "HTTP_404"
    assert "request_id" in body["error"]


def test_wildcard_cors_rejected() -> None:
    with pytest.raises(ValueError, match="Wildcard CORS"):
        Settings(cors_origins="*")


def test_production_forbids_debug_mode() -> None:
    with pytest.raises(ValueError, match="DEBUG must be false"):
        Settings(app_env="production", debug=True)


def test_production_forbids_sqlite() -> None:
    with pytest.raises(ValueError, match="SQLite is not permitted"):
        Settings(app_env="production", database_url="sqlite:///./test.db")
