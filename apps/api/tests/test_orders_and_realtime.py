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
def phase5_env() -> Generator[TestClient, None, None]:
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


def test_order_lifecycle_history_partial_serve_cancel_and_transfer(
    phase5_env: TestClient,
) -> None:
    client = phase5_env

    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Bistro Nine",
            "branch_name": "Main",
            "owner_full_name": "Meera Joshi",
            "owner_email": "owner@bistronine.in",
            "owner_password": "StrongPass123",
        },
    )
    assert ob.status_code == 201
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create tables, waiter, category & item
    t1 = client.post(f"{base}/tables", headers=owner_h, json={"table_number": "T1"})
    t2 = client.post(f"{base}/tables", headers=owner_h, json={"table_number": "T2"})
    t1_id, t2_id = t1.json()["id"], t2.json()["id"]

    waiter = client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@bistronine.in",
            "full_name": "Karan",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    )
    waiter_id = waiter.json()["id"]
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@bistronine.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}

    cat = client.post(
        f"{base.split('/branches')[0]}/menu/categories",
        headers=owner_h,
        json={"name": "Mains"},
    )
    item = client.post(
        f"{base.split('/branches')[0]}/menu/items",
        headers=owner_h,
        json={"category_id": cat.json()["id"], "name": "Dal Makhani", "base_price": "320.00"},
    )
    item_id = item.json()["id"]

    # Create staff order
    created = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={
            "table_id": t1_id,
            "priority": "HIGH",
            "items": [{"menu_item_id": item_id, "quantity": 2}],
            "idempotency_key": "staff-idem-00001",
        },
    )
    assert created.status_code == 201, created.text
    order = created.json()
    order_id = order["id"]
    order_item_id = order["items"][0]["id"]
    assert len(order["status_history"]) == 1

    # Assign waiter & transfer order to T2
    assert (
        client.post(
            f"{base}/orders/{order_id}/assign-waiter",
            headers=owner_h,
            json={"waiter_id": waiter_id},
        ).status_code
        == 200
    )
    xfer = client.post(
        f"{base}/orders/{order_id}/transfer",
        headers=owner_h,
        json={"target_table_id": t2_id},
    )
    assert xfer.status_code == 200
    assert xfer.json()["table_id"] == t2_id

    # Invalid jump PENDING -> COMPLETED must fail
    assert (
        client.post(
            f"{base}/orders/{order_id}/status",
            headers=owner_h,
            json={"status": "COMPLETED"},
        ).status_code
        == 409
    )

    # Valid transitions: PENDING -> ACCEPTED -> PREPARING
    for st in ("ACCEPTED", "PREPARING"):
        res = client.post(f"{base}/orders/{order_id}/status", headers=owner_h, json={"status": st})
        assert res.status_code == 200

    # Partial serve 1/2 stays PREPARING; full serve 2/2 auto-advances to SERVED
    p1 = client.post(
        f"{base}/orders/{order_id}/items/{order_item_id}/serve",
        headers=waiter_h,
        json={"served_quantity": 1},
    )
    assert p1.status_code == 200
    assert p1.json()["status"] == "PREPARING"
    p2 = client.post(
        f"{base}/orders/{order_id}/items/{order_item_id}/serve",
        headers=waiter_h,
        json={"served_quantity": 2},
    )
    assert p2.status_code == 200
    assert p2.json()["status"] == "SERVED"

    # Waiter cannot cancel order
    assert (
        client.post(
            f"{base}/orders/{order_id}/status",
            headers=waiter_h,
            json={"status": "CANCELLED", "reason": "Test"},
        ).status_code
        == 403
    )

    # Owner completes order and history is immutable and complete
    done = client.post(
        f"{base}/orders/{order_id}/status",
        headers=owner_h,
        json={"status": "COMPLETED"},
    )
    assert done.status_code == 200
    statuses = [h["to_status"] for h in done.json()["status_history"]]
    assert statuses == ["PENDING", "ACCEPTED", "PREPARING", "SERVED", "COMPLETED"]

    # Second order cancellation requires reason
    ord2 = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 1}]},
    )
    ord2_id = ord2.json()["id"]
    assert (
        client.post(
            f"{base}/orders/{ord2_id}/status",
            headers=owner_h,
            json={"status": "CANCELLED"},
        ).status_code
        == 400
    )
    cancelled = client.post(
        f"{base}/orders/{ord2_id}/status",
        headers=owner_h,
        json={"status": "CANCELLED", "reason": "Guest left"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["cancellation_reason"] == "Guest left"
