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
def phase4_env() -> Generator[TestClient, None, None]:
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


def test_menu_crud_and_public_qr_ordering_flow(phase4_env: TestClient) -> None:
    client = phase4_env

    # Onboard restaurant
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Curry Craft",
            "city": "Pune",
            "branch_name": "Main",
            "owner_full_name": "Rohan Kulkarni",
            "owner_email": "owner@currycraft.in",
            "owner_password": "StrongPass123",
        },
    )
    assert ob.status_code == 201, ob.text
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]

    # Create a table & grab QR token
    tbl = client.post(
        f"/api/v1/restaurants/{rest_id}/branches/{branch_id}/tables",
        headers=owner_h,
        json={"table_number": "T1", "capacity": 4},
    )
    assert tbl.status_code == 201
    qr_token = tbl.json()["qr_token"]

    # Create menu category
    cat = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Starters", "description": "Hot appetizers"},
    )
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    # Create menu item with variant and addon
    item = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={
            "category_id": cat_id,
            "name": "Paneer Tikka",
            "description": "Char-grilled cottage cheese",
            "base_price": "280.00",
            "dietary_type": "VEG",
            "variants": [
                {"name": "Half", "price_delta": "0.00", "is_default": True},
                {"name": "Full", "price_delta": "140.00", "is_default": False},
            ],
            "addons": [
                {"name": "Extra Mint Chutney", "price": "20.00"},
            ],
        },
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["id"]
    full_variant_id = next(v["id"] for v in item.json()["variants"] if v["name"] == "Full")
    addon_id = item.json()["addons"][0]["id"]

    # Public QR menu returns categories & items without login
    pub_menu = client.get(f"/api/v1/qr/{qr_token}/menu")
    assert pub_menu.status_code == 200
    assert pub_menu.json()["restaurant_name"] == "Curry Craft"
    assert len(pub_menu.json()["items"]) == 1

    # Place order with idempotency key (Full: 280 + 140 + 20 = 440 x 2 = 880, +5% tax = 924)
    order_payload = {
        "items": [
            {
                "menu_item_id": item_id,
                "variant_id": full_variant_id,
                "addon_ids": [addon_id],
                "quantity": 2,
                "special_instructions": "Less spicy",
            }
        ],
        "idempotency_key": "idem-qr-test-0001",
    }
    ord1 = client.post(f"/api/v1/qr/{qr_token}/orders", json=order_payload)
    assert ord1.status_code == 201, ord1.text
    body1 = ord1.json()
    assert body1["subtotal_amount"] == "880.00"
    assert body1["tax_amount"] == "44.00"
    assert body1["total_amount"] == "924.00"

    # Replaying same idempotency key must return the exact same order (no duplicate)
    ord2 = client.post(f"/api/v1/qr/{qr_token}/orders", json=order_payload)
    assert ord2.status_code == 201
    assert ord2.json()["order_number"] == body1["order_number"]

    # Track table orders
    orders_list = client.get(f"/api/v1/qr/{qr_token}/orders")
    assert orders_list.status_code == 200
    assert len(orders_list.json()) == 1

    # Customer requests bill -> updates table status to BILL_REQUESTED
    req = client.post(
        f"/api/v1/qr/{qr_token}/service-requests",
        json={"request_type": "BILL", "note": "Card payment"},
    )
    assert req.status_code == 201
    tables_after = client.get(
        f"/api/v1/restaurants/{rest_id}/branches/{branch_id}/tables",
        headers=owner_h,
    )
    assert tables_after.json()[0]["status"] == "BILL_REQUESTED"

    # Customer submits feedback
    fb = client.post(
        f"/api/v1/qr/{qr_token}/feedback",
        json={"rating": 5, "comment": "Excellent service"},
    )
    assert fb.status_code == 201

    # Mark item unavailable -> excluded from public menu and blocked from ordering
    upd = client.patch(
        f"/api/v1/restaurants/{rest_id}/menu/items/{item_id}",
        headers=owner_h,
        json={"is_available": False},
    )
    assert upd.status_code == 200
    pub_after = client.get(f"/api/v1/qr/{qr_token}/menu")
    assert pub_after.json()["items"] == []
    blocked = client.post(
        f"/api/v1/qr/{qr_token}/orders",
        json={"items": [{"menu_item_id": item_id, "quantity": 1}]},
    )
    assert blocked.status_code == 400
