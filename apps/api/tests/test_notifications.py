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
def phase17_env() -> Generator[TestClient, None, None]:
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


def test_notifications_dispatch_read_and_opt_out_preferences(phase17_env: TestClient) -> None:
    client = phase17_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Notify Diner",
            "branch_name": "Main",
            "owner_full_name": "Tara Rao",
            "owner_email": "owner@notifydiner.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    owner_id = ob.json()["user"]["id"]

    # Send in-app notification & mark read
    n1 = client.post(
        "/api/v1/notifications",
        headers=owner_h,
        json={
            "recipient_user_id": owner_id,
            "channel": "IN_APP",
            "priority": "HIGH",
            "title": "Low Stock Alert",
            "body": "Paneer dropped below minimum stock level.",
        },
    )
    assert n1.status_code == 201
    assert n1.json()["delivery_status"] == "DELIVERED"
    nid = n1.json()["id"]

    unread = client.get("/api/v1/notifications?unread_only=true", headers=owner_h).json()
    assert len(unread) == 1

    read = client.post(f"/api/v1/notifications/{nid}/read", headers=owner_h)
    assert read.status_code == 200
    assert read.json()["is_read"] is True

    # Opt out of SMS -> dispatch records SKIPPED_OPT_OUT
    client.put(
        "/api/v1/notifications/preferences",
        headers=owner_h,
        json={"channel": "SMS", "enabled": False},
    )
    n2 = client.post(
        "/api/v1/notifications",
        headers=owner_h,
        json={
            "recipient_user_id": owner_id,
            "channel": "SMS",
            "title": "Shift Reminder",
            "body": "Your shift starts in 30 minutes.",
        },
    )
    assert n2.status_code == 201
    assert n2.json()["delivery_status"] == "SKIPPED_OPT_OUT"
