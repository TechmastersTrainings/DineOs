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
def phase12_env() -> Generator[TestClient, None, None]:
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


def test_expenses_profit_summary_and_role_guards(phase12_env: TestClient) -> None:
    client = phase12_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Ledger Bistro",
            "branch_name": "Main",
            "owner_full_name": "Ritu Sharma",
            "owner_email": "owner@ledgerbistro.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Waiter strictly blocked from expenses & financial summaries
    client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@ledgerbistro.in",
            "full_name": "Aman",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    )
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@ledgerbistro.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}
    assert client.get(f"{base}/finance/expenses", headers=waiter_h).status_code == 403
    assert client.get(f"{base}/finance/summary", headers=waiter_h).status_code == 403

    # Create order & paid invoice: subtotal 1000, discount 100, tax 45, refund 50
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Mains"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Thali", "base_price": "500.00"},
    ).json()["id"]
    order_id = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 2}]},
    ).json()["id"]
    inv_id = client.post(
        f"{base}/billing/invoices",
        headers=owner_h,
        json={"order_id": order_id, "discount_amount": "100.00"},
    ).json()["id"]
    client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "UPI", "amount": "945.00", "transaction_ref": "UPI-FIN-001"},
    )
    client.post(
        f"{base}/billing/invoices/{inv_id}/refunds",
        headers=owner_h,
        json={"amount": "50.00", "reason": "Partial complaint"},
    )

    # Record operating expenses: Rent 200, Electricity 100
    assert (
        client.post(
            f"{base}/finance/expenses",
            headers=owner_h,
            json={
                "category": "RENT",
                "title": "Daily rent share",
                "amount": "200.00",
                "expense_date": date.today().isoformat(),
                "payment_method": "BANK_TRANSFER",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"{base}/finance/expenses",
            headers=owner_h,
            json={
                "category": "ELECTRICITY",
                "title": "Power bill share",
                "amount": "100.00",
                "expense_date": date.today().isoformat(),
            },
        ).status_code
        == 201
    )

    summary = client.get(f"{base}/finance/summary", headers=owner_h).json()
    assert summary["gross_revenue"] == "1000.00"
    assert summary["discounts_total"] == "100.00"
    assert summary["refunds_total"] == "50.00"
    assert summary["net_revenue"] == "850.00"
    assert summary["tax_total"] == "45.00"
    assert summary["operating_expenses"] == "300.00"
    assert summary["estimated_net_profit"] == "550.00"
