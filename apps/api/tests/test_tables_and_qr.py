import os
import uuid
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
def phase3_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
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
        yield client, sf
    app.dependency_overrides.clear()
    engine.dispose()


def _onboard(client: TestClient, email: str = "owner@spiceroom.in") -> dict[str, object]:
    res = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Spice Room",
            "cuisine_type": "Indian",
            "city": "Bengaluru",
            "branch_name": "Indiranagar",
            "owner_full_name": "Arjun Mehta",
            "owner_email": email,
            "owner_phone": "+919876543210",
            "owner_password": "StrongPass123",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_self_service_onboarding_and_duplicate_email_guard(
    phase3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _sf = phase3_env
    data = _onboard(client)
    assert data["user"]["role"] == "OWNER"
    assert len(data["user"]["branch_ids"]) == 1
    assert "dineos_refresh_token" in client.cookies

    dup = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Another Place",
            "owner_full_name": "Someone Else",
            "owner_email": "owner@spiceroom.in",
            "owner_password": "StrongPass123",
        },
    )
    assert dup.status_code == 409


def test_tables_qr_pdf_rotation_sessions_merge_split_transfer(
    phase3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _sf = phase3_env
    onboard = _onboard(client)
    owner_h = {"Authorization": f"Bearer {onboard['access_token']}"}
    rest_id = onboard["user"]["restaurant_id"]
    branch_id = onboard["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}/tables"

    # Create floor
    floor_res = client.post(
        f"/api/v1/restaurants/{rest_id}/branches/{branch_id}/floors",
        headers=owner_h,
        json={"name": "Ground Floor", "floor_number": 0, "seating_capacity": 40},
    )
    assert floor_res.status_code == 201
    floor_id = floor_res.json()["id"]

    # Create waiter
    waiter_res = client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter1@spiceroom.in",
            "full_name": "Waiter One",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    )
    assert waiter_res.status_code == 201
    waiter_id = waiter_res.json()["id"]

    # Create 3 tables
    t1 = client.post(
        base,
        headers=owner_h,
        json={"table_number": "t1", "label": "Window", "capacity": 4, "floor_id": floor_id},
    )
    t2 = client.post(base, headers=owner_h, json={"table_number": "T2", "capacity": 2})
    t3 = client.post(base, headers=owner_h, json={"table_number": "T3", "capacity": 6})
    assert t1.status_code == 201 and t2.status_code == 201 and t3.status_code == 201
    t1_id, t2_id, t3_id = t1.json()["id"], t2.json()["id"], t3.json()["id"]
    old_qr = t1.json()["qr_token"]
    assert t1.json()["table_number"] == "T1"
    assert len(old_qr) >= 32
    assert t1_id not in old_qr

    # Assign waiter
    assign_res = client.post(
        f"{base}/{t1_id}/assign-waiter",
        headers=owner_h,
        json={"waiter_id": waiter_id},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assigned_waiter_id"] == waiter_id

    # Public QR lookup exposes zero internal IDs
    qr_res = client.get(f"/api/v1/qr/{old_qr}")
    assert qr_res.status_code == 200
    qr_body = qr_res.json()
    assert qr_body["restaurant_name"] == "Spice Room"
    assert qr_body["table_number"] == "T1"
    assert "id" not in qr_body
    assert "restaurant_id" not in qr_body
    assert "branch_id" not in qr_body

    # Start public session via QR
    pub_sess = client.post(f"/api/v1/qr/{old_qr}/session?guest_count=3")
    assert pub_sess.status_code == 200
    assert pub_sess.json()["status"] == "ACTIVE"

    # Download printable PDF QR card
    pdf_res = client.get(f"{base}/{t1_id}/qr-pdf", headers=owner_h)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # Rotate QR invalidates old token immediately
    rot_res = client.post(f"{base}/{t1_id}/rotate-qr", headers=owner_h)
    assert rot_res.status_code == 200
    new_qr = rot_res.json()["qr_token"]
    assert new_qr != old_qr
    assert client.get(f"/api/v1/qr/{old_qr}").status_code == 404
    assert client.get(f"/api/v1/qr/{new_qr}").status_code == 200

    # Transfer T1 -> T3 (AVAILABLE)
    xfer = client.post(
        f"{base}/{t1_id}/transfer",
        headers=owner_h,
        json={"target_table_id": t3_id},
    )
    assert xfer.status_code == 200
    assert xfer.json()["status"] == "OCCUPIED"

    # Merge T2 into T3, then split
    merge = client.post(
        f"{base}/{t3_id}/merge",
        headers=owner_h,
        json={"source_table_ids": [t2_id]},
    )
    assert merge.status_code == 200
    split = client.post(f"{base}/{t3_id}/split", headers=owner_h)
    assert split.status_code == 200
    assert len(split.json()) == 1

    # Close session moves table to CLEANING
    close_res = client.post(f"{base}/{t3_id}/close-session", headers=owner_h)
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "CLEANING"

    # Reservation anchor on T1
    reserve_res = client.post(
        f"{base}/reservations",
        headers=owner_h,
        json={
            "table_id": t1_id,
            "guest_name": "Priya Nair",
            "guest_phone": "+919800011223",
            "guest_count": 4,
            "reserved_for": (datetime.now(UTC) + timedelta(hours=3)).isoformat(),
        },
    )
    assert reserve_res.status_code == 201
    assert len(client.get(f"{base}/reservations", headers=owner_h).json()) == 1

    # Waiter cannot create tables or rotate QR
    waiter_login = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter1@spiceroom.in", "password": "StrongPass123"},
    )
    waiter_h = {"Authorization": f"Bearer {waiter_login.json()['access_token']}"}
    assert client.post(base, headers=waiter_h, json={"table_number": "T99"}).status_code == 403
    assert client.post(f"{base}/{t1_id}/rotate-qr", headers=waiter_h).status_code == 403
    assert isinstance(uuid.UUID(t1_id), uuid.UUID)
