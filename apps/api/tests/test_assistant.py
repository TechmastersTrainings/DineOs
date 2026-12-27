import os
from collections.abc import Generator
from datetime import date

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
def phase18_env() -> Generator[TestClient, None, None]:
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


def _onboard(client: TestClient, name: str, email: str) -> tuple[dict[str, str], str, str]:
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": name,
            "branch_name": "Main",
            "owner_full_name": "Owner User",
            "owner_email": email,
            "owner_password": "StrongPass123",
        },
    )
    assert ob.status_code == 201
    data = ob.json()
    return (
        {"Authorization": f"Bearer {data['access_token']}"},
        data["user"]["restaurant_id"],
        data["user"]["branch_ids"][0],
    )


def _create_staff_token(
    client: TestClient,
    owner_h: dict[str, str],
    rest_id: str,
    branch_id: str,
    email: str,
    role: str,
) -> dict[str, str]:
    res = client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "full_name": f"{role.title()} Staff",
            "email": email,
            "password": "StaffPass123!",
            "role": role,
            "restaurant_id": rest_id,
            "branch_ids": [branch_id],
        },
    )
    assert res.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StaffPass123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_assistant_grounded_answers_and_data_classification(phase18_env: TestClient) -> None:
    client = phase18_env
    owner_h, rest_id, branch_id = _onboard(client, "Spice Route", "owner@spiceroute.in")
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"
    ask_url = f"/api/v1/restaurants/{rest_id}/assistant/ask"

    # Seed menu item, order, invoice & payment
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Mains"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Butter Paneer", "base_price": "300.00"},
    ).json()["id"]
    order_id = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 3}]},
    ).json()["id"]
    inv_id = client.post(
        f"{base}/billing/invoices",
        headers=owner_h,
        json={"order_id": order_id},
    ).json()["id"]
    client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "UPI", "amount": "945.00", "transaction_ref": "UPI-AI-001"},
    )

    # Seed low-stock ingredient
    client.post(
        f"{base}/inventory/ingredients",
        headers=owner_h,
        json={
            "name": "Fresh Paneer",
            "category": "Dairy",
            "unit": "kg",
            "opening_stock": "2.000",
            "min_stock_level": "5.000",
            "unit_cost": "400.00",
        },
    )

    # Seed expense
    client.post(
        f"{base}/finance/expenses",
        headers=owner_h,
        json={
            "category": "RENT",
            "title": "Monthly Lease",
            "amount": "25000.00",
            "expense_date": str(date.today()),
            "payment_method": "BANK_TRANSFER",
        },
    )

    # 1. Revenue query -> ACTUAL
    r_rev = client.post(ask_url, headers=owner_h, json={"question": "What is today's revenue?"})
    assert r_rev.status_code == 200
    assert r_rev.json()["data_type"] == "ACTUAL"
    assert r_rev.json()["read_only"] is True
    assert "900.00" in r_rev.json()["answer"]

    # 2. Best-selling dish -> ACTUAL
    r_dish = client.post(ask_url, headers=owner_h, json={"question": "Which dish sells the most?"})
    assert r_dish.status_code == 200
    assert r_dish.json()["data_type"] == "ACTUAL"
    assert "Butter Paneer" in r_dish.json()["answer"]

    # 3. Low stock -> ACTUAL
    r_low = client.post(
        ask_url, headers=owner_h, json={"question": "Which ingredients are running low?"}
    )
    assert r_low.status_code == 200
    assert r_low.json()["data_type"] == "ACTUAL"
    assert "Fresh Paneer" in r_low.json()["answer"]

    # 4. Reorder suggestion -> RECOMMENDATION (not ACTUAL)
    r_buy = client.post(
        ask_url, headers=owner_h, json={"question": "What should I purchase tomorrow?"}
    )
    assert r_buy.status_code == 200
    assert r_buy.json()["data_type"] == "RECOMMENDATION"
    assert r_buy.json()["metrics"][0]["data_type"] == "RECOMMENDATION"
    assert "Order 8.000 kg" in r_buy.json()["metrics"][0]["value"]

    # 5. Highest expenses -> ACTUAL
    r_exp = client.post(
        ask_url, headers=owner_h, json={"question": "What are my highest expenses?"}
    )
    assert r_exp.status_code == 200
    assert "RENT" in r_exp.json()["answer"]

    # 6. Sensitive mutation blocked
    r_block = client.post(
        ask_url, headers=owner_h, json={"question": "Please issue refund now for invoice 1"}
    )
    assert r_block.status_code == 200
    assert r_block.json()["intent"] == "sensitive_action_blocked"
    assert r_block.json()["read_only"] is True


def test_assistant_rbac_and_tenant_isolation(phase18_env: TestClient) -> None:
    client = phase18_env
    owner_a_h, rest_a_id, branch_a_id = _onboard(client, "Alpha Cafe", "owner@alpha.in")
    owner_b_h, _, _ = _onboard(client, "Beta Cafe", "owner@beta.in")

    manager_h = _create_staff_token(
        client, owner_a_h, rest_a_id, branch_a_id, "mgr@alpha.in", "MANAGER"
    )
    waiter_h = _create_staff_token(
        client, owner_a_h, rest_a_id, branch_a_id, "waiter@alpha.in", "WAITER"
    )
    ask_url = f"/api/v1/restaurants/{rest_a_id}/assistant/ask"

    # Waiter blocked completely
    assert (
        client.post(ask_url, headers=waiter_h, json={"question": "Which dish sells the most?"})
    ).status_code == 403

    # Manager allowed operational questions
    assert (
        client.post(
            ask_url, headers=manager_h, json={"question": "Which ingredients are running low?"}
        )
    ).status_code == 200

    # Manager blocked from sensitive financial questions
    assert (
        client.post(ask_url, headers=manager_h, json={"question": "What is today's revenue?"})
    ).status_code == 403
    assert (
        client.post(ask_url, headers=manager_h, json={"question": "What are my highest expenses?"})
    ).status_code == 403

    # Cross-tenant owner blocked
    assert (
        client.post(ask_url, headers=owner_b_h, json={"question": "What is today's revenue?"})
    ).status_code == 403
