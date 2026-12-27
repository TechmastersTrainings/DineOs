import os
from collections.abc import Generator
from datetime import date, timedelta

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
def phase11_env() -> Generator[TestClient, None, None]:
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


def test_shifts_attendance_leave_and_performance(phase11_env: TestClient) -> None:
    client = phase11_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Sunrise Cafe",
            "branch_name": "Main",
            "owner_full_name": "Anita Desai",
            "owner_email": "owner@sunrise.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}/employees"

    waiter_id = client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@sunrise.in",
            "full_name": "Rahul",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    ).json()["id"]
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@sunrise.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}

    # Owner schedules shift for waiter
    shift = client.post(
        f"{base}/shifts",
        headers=owner_h,
        json={
            "user_id": waiter_id,
            "shift_date": date.today().isoformat(),
            "start_time": "10:00",
            "end_time": "18:00",
        },
    )
    assert shift.status_code == 201

    # Waiter checks in & checks out
    ci = client.post(f"{base}/check-in", headers=waiter_h, json={"notes": "On time"})
    assert ci.status_code == 201
    co = client.post(f"{base}/check-out", headers=waiter_h)
    assert co.status_code == 200
    assert co.json()["check_out_at"] is not None

    # Waiter submits leave request; cannot self-approve
    leave = client.post(
        f"{base}/leaves",
        headers=waiter_h,
        json={
            "start_date": (date.today() + timedelta(days=5)).isoformat(),
            "end_date": (date.today() + timedelta(days=6)).isoformat(),
            "reason": "Family event",
        },
    )
    assert leave.status_code == 201
    leave_id = leave.json()["id"]
    assert (
        client.post(
            f"{base}/leaves/{leave_id}/review",
            headers=waiter_h,
            json={"decision": "APPROVED"},
        ).status_code
        == 403
    )
    approved = client.post(
        f"{base}/leaves/{leave_id}/review",
        headers=owner_h,
        json={"decision": "APPROVED"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    # Performance summary visible to Owner, blocked for Waiter
    assert client.get(f"{base}/performance", headers=waiter_h).status_code == 403
    perf = client.get(f"{base}/performance", headers=owner_h).json()
    rahul = next(p for p in perf if p["user_id"] == waiter_id)
    assert rahul["shifts_count"] == 1
    assert rahul["attendance_days"] == 1
