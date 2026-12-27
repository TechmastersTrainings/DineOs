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
def phase13_env() -> Generator[TestClient, None, None]:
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


def test_crm_customer_consent_loyalty_and_complaints(phase13_env: TestClient) -> None:
    client = phase13_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Guest First",
            "branch_name": "Main",
            "owner_full_name": "Sonia Kapoor",
            "owner_email": "owner@guestfirst.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    base = f"/api/v1/restaurants/{rest_id}/crm"

    # Create customer (marketing consent defaults to False)
    cust = client.post(
        f"{base}/customers",
        headers=owner_h,
        json={"full_name": "Amit Joshi", "phone": "+919811122233"},
    )
    assert cust.status_code == 201
    cid = cust.json()["id"]
    assert cust.json()["marketing_consent"] is False
    assert cust.json()["segment"] == "NEW"
    assert cust.json()["referral_code"].startswith("REF-")

    # Opt-in consent explicitly
    cons = client.patch(
        f"{base}/customers/{cid}/consent",
        headers=owner_h,
        json={"marketing_consent": True},
    )
    assert cons.status_code == 200
    assert cons.json()["marketing_consent"] is True

    # Earn 350 points -> SILVER tier; redeem 50 points -> 300 points
    earn = client.post(
        f"{base}/customers/{cid}/loyalty",
        headers=owner_h,
        json={"points_delta": 350, "reason": "Welcome bonus"},
    )
    assert earn.status_code == 200
    assert earn.json()["loyalty_points"] == 350
    assert earn.json()["membership_tier"] == "SILVER"

    redeem = client.post(
        f"{base}/customers/{cid}/loyalty",
        headers=owner_h,
        json={"points_delta": -50, "reason": "Discount redemption"},
    )
    assert redeem.status_code == 200
    assert redeem.json()["loyalty_points"] == 300

    # Complaint create & resolve
    comp = client.post(
        f"{base}/complaints",
        headers=owner_h,
        json={
            "customer_id": cid,
            "subject": "Cold starter",
            "description": "Served lukewarm",
        },
    )
    assert comp.status_code == 201
    resolved = client.post(
        f"{base}/complaints/{comp.json()['id']}/resolve",
        headers=owner_h,
        json={"resolution_note": "Replaced dish and apologized"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
