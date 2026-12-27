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
def phase7_env() -> Generator[TestClient, None, None]:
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


def test_waiter_summary_my_tables_add_items_and_request_bill(phase7_env: TestClient) -> None:
    client = phase7_env

    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Olive Table",
            "branch_name": "Main",
            "owner_full_name": "Neha Verma",
            "owner_email": "owner@olivetable.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create waiter and assign a table
    waiter_id = client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@olivetable.in",
            "full_name": "Suresh",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    ).json()["id"]
    table_id = client.post(
        f"{base}/tables",
        headers=owner_h,
        json={"table_number": "T1", "assigned_waiter_id": waiter_id},
    ).json()["id"]

    # Create menu item
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Mains"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Veg Pulao", "base_price": "200.00"},
    ).json()["id"]

    # Login as waiter
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@olivetable.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}

    # Waiter sees assigned table
    my_tables = client.get(f"{base}/waiter/my-tables", headers=waiter_h)
    assert my_tables.status_code == 200
    assert [t["id"] for t in my_tables.json()] == [table_id]

    # Waiter creates order and then adds an extra item
    order = client.post(
        f"{base}/orders",
        headers=waiter_h,
        json={"table_id": table_id, "items": [{"menu_item_id": item_id, "quantity": 1}]},
    ).json()
    added = client.post(
        f"{base}/waiter/orders/{order['id']}/add-items",
        headers=waiter_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 2}]},
    )
    assert added.status_code == 200
    assert added.json()["subtotal_amount"] == "600.00"
    assert added.json()["items_count"] == 2

    # Waiter requests bill -> table status becomes BILL_REQUESTED
    bill = client.post(
        f"{base}/waiter/tables/{table_id}/request-bill",
        headers=waiter_h,
        json={"note": "UPI payment"},
    )
    assert bill.status_code == 201
    assert (
        client.get(f"{base}/waiter/my-tables", headers=waiter_h).json()[0]["status"]
        == "BILL_REQUESTED"
    )

    # Summary reflects live activity
    summary = client.get(f"{base}/waiter/summary", headers=waiter_h).json()
    assert summary["assigned_tables_count"] == 1
    assert summary["active_orders_count"] == 1
    assert summary["open_service_requests_count"] == 1
