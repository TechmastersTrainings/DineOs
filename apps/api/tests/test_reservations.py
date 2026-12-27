import os
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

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
def phase14_env() -> Generator[TestClient, None, None]:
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


def test_public_reservation_consent_waitlist_and_status_lifecycle(phase14_env: TestClient) -> None:
    client = phase14_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Cedar Lounge",
            "branch_name": "Main",
            "owner_full_name": "Kunal Rao",
            "owner_email": "owner@cedarlounge.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    slug = client.get(f"/api/v1/restaurants/{rest_id}", headers=owner_h).json()["slug"]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create a 4-seat table
    table_id = client.post(
        f"{base}/tables",
        headers=owner_h,
        json={"table_number": "T1", "capacity": 4},
    ).json()["id"]

    when = (datetime.now(UTC) + timedelta(days=1)).isoformat()

    # Public booking without consent must fail
    no_consent = client.post(
        f"/api/v1/public/restaurants/{slug}/reservations",
        json={
            "guest_name": "Maya Singh",
            "guest_phone": "+919822233344",
            "guest_count": 2,
            "reserved_for": when,
            "consent_accepted": False,
        },
    )
    assert no_consent.status_code == 400

    # Public booking with consent confirms & reserves T1
    pub1 = client.post(
        f"/api/v1/public/restaurants/{slug}/reservations",
        json={
            "guest_name": "Maya Singh",
            "guest_phone": "+919822233344",
            "guest_count": 2,
            "reserved_for": when,
            "consent_accepted": True,
        },
    )
    assert pub1.status_code == 201
    assert pub1.json()["status"] == "CONFIRMED"
    assert pub1.json()["confirmation_code"].startswith("RES-")

    # Second booking while T1 is already RESERVED goes to WAITLIST
    pub2 = client.post(
        f"/api/v1/public/restaurants/{slug}/reservations",
        json={
            "guest_name": "Rohan Das",
            "guest_phone": "+919833344455",
            "guest_count": 2,
            "reserved_for": when,
            "consent_accepted": True,
        },
    )
    assert pub2.status_code == 201
    assert pub2.json()["status"] == "WAITLIST"

    # Staff lists & cancels first reservation -> T1 returns to AVAILABLE
    rows = client.get(f"{base}/reservations", headers=owner_h).json()
    assert len(rows) == 2
    first_id = rows[0]["id"]
    cancelled = client.post(
        f"{base}/reservations/{first_id}/status",
        headers=owner_h,
        json={"status": "CANCELLED"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    tables = client.get(f"{base}/tables", headers=owner_h).json()
    assert tables[0]["id"] == table_id
    assert tables[0]["status"] == "AVAILABLE"
