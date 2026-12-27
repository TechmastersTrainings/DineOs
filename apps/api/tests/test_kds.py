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
def phase6_env() -> Generator[TestClient, None, None]:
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


def test_kds_queue_accept_station_item_status_and_performance(phase6_env: TestClient) -> None:
    client = phase6_env

    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Ember Kitchen",
            "branch_name": "Main",
            "owner_full_name": "Vikram Shah",
            "owner_email": "owner@emberkitchen.in",
            "owner_password": "StrongPass123",
        },
    )
    assert ob.status_code == 201
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create waiter (must be blocked from KDS)
    client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@emberkitchen.in",
            "full_name": "Ravi",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    )
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@emberkitchen.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}
    assert client.get(f"{base}/kds/queue", headers=waiter_h).status_code == 403

    # Create menu category and 2 items
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Grill"},
    ).json()["id"]
    item1_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Tandoori Roti", "base_price": "40.00"},
    ).json()["id"]
    item2_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Lassi", "base_price": "90.00"},
    ).json()["id"]

    # Create URGENT order and NORMAL order
    ord_norm = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"priority": "NORMAL", "items": [{"menu_item_id": item1_id, "quantity": 2}]},
    ).json()
    ord_urg = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={
            "priority": "URGENT",
            "items": [
                {"menu_item_id": item1_id, "quantity": 1},
                {"menu_item_id": item2_id, "quantity": 1},
            ],
        },
    ).json()

    # Queue orders URGENT before NORMAL
    queue = client.get(f"{base}/kds/queue", headers=owner_h).json()
    assert [o["id"] for o in queue] == [ord_urg["id"], ord_norm["id"]]

    # Accept urgent order -> starts cooking timer
    acc = client.post(f"{base}/kds/orders/{ord_urg['id']}/accept", headers=owner_h)
    assert acc.status_code == 200
    assert acc.json()["status"] == "ACCEPTED"
    assert acc.json()["prep_started_at"] is not None

    u_item1 = acc.json()["items"][0]["id"]
    u_item2 = acc.json()["items"][1]["id"]

    # Start first item on GRILL -> auto-advances order to PREPARING
    s1 = client.post(
        f"{base}/kds/orders/{ord_urg['id']}/items/{u_item1}/status",
        headers=owner_h,
        json={"prep_status": "PREPARING", "station": "GRILL"},
    )
    assert s1.status_code == 200
    assert s1.json()["status"] == "PREPARING"

    # Station filter matches only GRILL order
    grill_q = client.get(f"{base}/kds/queue?station=GRILL", headers=owner_h).json()
    assert [o["id"] for o in grill_q] == [ord_urg["id"]]

    # Mark both items READY -> auto-advances order to READY and records ready_at
    client.post(
        f"{base}/kds/orders/{ord_urg['id']}/items/{u_item1}/status",
        headers=owner_h,
        json={"prep_status": "READY"},
    )
    done = client.post(
        f"{base}/kds/orders/{ord_urg['id']}/items/{u_item2}/status",
        headers=owner_h,
        json={"prep_status": "READY", "station": "BAR"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "READY"
    assert done.json()["ready_at"] is not None

    # Performance metrics reflect real DB records
    perf = client.get(f"{base}/kds/performance", headers=owner_h).json()
    assert perf["active_queue_count"] == 1
    assert perf["ready_or_completed_count"] == 1
