import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEBUG", "false")

from app.core.database import get_db
from app.core.rate_limit import reset_in_memory_rate_limits
from app.main import create_app
from app.models import Base


@pytest.fixture
def phase16_env() -> Generator[TestClient, None, None]:
    reset_in_memory_rate_limits()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    sf = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)

    def override_get_db() -> Generator[Session, None, None]:
        session = sf()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def test_automation_idempotency_and_financial_approval_gate(phase16_env: TestClient) -> None:
    client = phase16_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Auto Kitchen",
            "branch_name": "Main",
            "owner_full_name": "Devika Rao",
            "owner_email": "owner@autokitchen.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    base = f"/api/v1/restaurants/{rest_id}/automations"

    # Non-sensitive rule
    r1 = client.post(
        f"{base}/rules",
        headers=owner_h,
        json={
            "name": "Low Stock Alert",
            "trigger_event": "inventory.low_stock",
            "action_type": "NOTIFY_MANAGER",
        },
    )
    assert r1.status_code == 201
    assert r1.json()["requires_approval"] is False

    # Sensitive financial rule MUST force requires_approval=True
    r2 = client.post(
        f"{base}/rules",
        headers=owner_h,
        json={
            "name": "Auto Refund",
            "trigger_event": "order.delayed",
            "action_type": "ISSUE_REFUND",
            "requires_approval": False,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["requires_approval"] is True

    # Evaluate low stock twice with same idempotency_key -> only 1 execution record
    e1 = client.post(
        f"{base}/evaluate",
        headers=owner_h,
        json={"trigger_event": "inventory.low_stock", "idempotency_key": "low-stock-evt-01"},
    )
    e2 = client.post(
        f"{base}/evaluate",
        headers=owner_h,
        json={"trigger_event": "inventory.low_stock", "idempotency_key": "low-stock-evt-01"},
    )
    assert e1.json()[0]["id"] == e2.json()[0]["id"]
    assert e1.json()[0]["status"] == "SUCCEEDED"

    # Financial trigger pauses in AWAITING_APPROVAL
    e3 = client.post(
        f"{base}/evaluate",
        headers=owner_h,
        json={"trigger_event": "order.delayed", "idempotency_key": "delay-evt-01"},
    )
    assert e3.json()[0]["status"] == "AWAITING_APPROVAL"
