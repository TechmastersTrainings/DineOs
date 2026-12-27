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
def phase9_env() -> Generator[TestClient, None, None]:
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


def test_inventory_movements_recipe_deduction_transfer_and_valuation(
    phase9_env: TestClient,
) -> None:
    client = phase9_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Fresh Pantry",
            "branch_name": "Main",
            "owner_full_name": "Kiran Patel",
            "owner_email": "owner@freshpantry.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    b1_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{b1_id}"

    # Create second branch for stock transfer test
    b2_id = client.post(
        f"/api/v1/restaurants/{rest_id}/branches",
        headers=owner_h,
        json={"name": "Branch 2", "code": "B2"},
    ).json()["id"]

    # Add ingredient: Paneer 10.000 kg @ 400.00
    ing = client.post(
        f"{base}/inventory/ingredients",
        headers=owner_h,
        json={
            "name": "Paneer",
            "category": "Dairy",
            "unit": "kg",
            "opening_stock": "10.000",
            "min_stock_level": "4.000",
            "unit_cost": "400.00",
        },
    )
    assert ing.status_code == 201
    ing_id = ing.json()["id"]

    # Map recipe: 0.250 kg Paneer per Paneer Curry
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Curries"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Paneer Curry", "base_price": "300.00"},
    ).json()["id"]
    rec = client.post(
        f"{base}/inventory/recipes",
        headers=owner_h,
        json={"menu_item_id": item_id, "ingredient_id": ing_id, "quantity_per_unit": "0.250"},
    )
    assert rec.status_code == 201

    # Place order for 4 Paneer Curries -> deducts 1.000 kg (10 -> 9 kg)
    order_id = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 4}]},
    ).json()["id"]
    ded = client.post(f"{base}/inventory/deduct-order/{order_id}", headers=owner_h)
    assert ded.status_code == 200
    assert ded.json()["deductions_recorded"] == 1

    # Transfer 5.5 kg to B2 -> B1 has 3.5 kg (triggers low-stock alert <= 4.0 kg)
    xfer = client.post(
        f"{base}/inventory/ingredients/{ing_id}/transfer",
        headers=owner_h,
        json={"target_branch_id": b2_id, "quantity": "5.500"},
    )
    assert xfer.status_code == 200
    assert xfer.json()["current_stock"] == "3.500"
    assert xfer.json()["is_low_stock"] is True

    # Log wastage 0.500 kg -> 3.000 kg
    waste = client.post(
        f"{base}/inventory/ingredients/{ing_id}/movements",
        headers=owner_h,
        json={"movement_type": "WASTAGE", "quantity": "0.500", "reason": "Spoilage"},
    )
    assert waste.status_code == 200
    assert waste.json()["current_stock"] == "3.000"

    # Valuation: 3.000 * 400.00 = 1200.00
    val = client.get(f"{base}/inventory/valuation", headers=owner_h).json()
    assert val["total_stock_value"] == "1200.00"
    assert val["low_stock_count"] == 1

    # Immutable ledger records all 4 movements (opening, deduction, transfer_out, wastage)
    moves = client.get(f"{base}/inventory/movements", headers=owner_h).json()
    assert len(moves) == 4
