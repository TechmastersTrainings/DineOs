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
def phase8_env() -> Generator[TestClient, None, None]:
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


def test_billing_invoice_split_payment_duplicate_guard_refund_pdf_and_closing(
    phase8_env: TestClient,
) -> None:
    client = phase8_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Copper Pan",
            "branch_name": "Main",
            "owner_full_name": "Asha Rao",
            "owner_email": "owner@copperpan.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Waiter strictly blocked from billing
    client.post(
        "/api/v1/users",
        headers=owner_h,
        json={
            "email": "waiter@copperpan.in",
            "full_name": "Dev",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [branch_id],
        },
    )
    waiter_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter@copperpan.in", "password": "StrongPass123"},
    ).json()["access_token"]
    waiter_h = {"Authorization": f"Bearer {waiter_tok}"}
    assert client.get(f"{base}/billing/invoices", headers=waiter_h).status_code == 403

    # Create menu item & order (2 x 500 = 1000)
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Specials"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "Platter", "base_price": "500.00"},
    ).json()["id"]
    table_id = client.post(
        f"{base}/tables",
        headers=owner_h,
        json={"table_number": "T1"},
    ).json()["id"]
    order_id = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"table_id": table_id, "items": [{"menu_item_id": item_id, "quantity": 2}]},
    ).json()["id"]

    # Discount 100 -> taxable 900 + CGST 22.50 + SGST 22.50 = 945.00
    inv = client.post(
        f"{base}/billing/invoices",
        headers=owner_h,
        json={"order_id": order_id, "order_type": "DINE_IN", "discount_amount": "100.00"},
    )
    assert inv.status_code == 201, inv.text
    inv_id = inv.json()["id"]
    assert inv.json()["total_amount"] == "945.00"
    assert inv.json()["status"] == "UNPAID"

    # Split payment 1: CASH 400.00 -> PARTIALLY_PAID
    p1 = client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "CASH", "amount": "400.00", "transaction_ref": "REF-CASH-001"},
    )
    assert p1.status_code == 200
    assert p1.json()["status"] == "PARTIALLY_PAID"

    # Duplicate transaction ref must fail with 409
    dup = client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "CASH", "amount": "100.00", "transaction_ref": "REF-CASH-001"},
    )
    assert dup.status_code == 409

    # Split payment 2: UPI 545.00 -> PAID, order COMPLETED, table CLEANING
    p2 = client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "UPI", "amount": "545.00", "transaction_ref": "REF-UPI-001"},
    )
    assert p2.status_code == 200
    assert p2.json()["status"] == "PAID"
    assert client.get(f"{base}/orders/{order_id}", headers=owner_h).json()["status"] == "COMPLETED"
    assert client.get(f"{base}/tables", headers=owner_h).json()[0]["status"] == "CLEANING"

    # PDF receipt returns valid PDF bytes
    pdf = client.get(f"{base}/billing/invoices/{inv_id}/receipt-pdf", headers=owner_h)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    # Refund 100.00 recorded safely
    ref = client.post(
        f"{base}/billing/invoices/{inv_id}/refunds",
        headers=owner_h,
        json={"amount": "100.00", "reason": "Delayed item"},
    )
    assert ref.status_code == 200
    assert ref.json()["refunded_amount"] == "100.00"

    # Reconciliation & cash closing
    recon = client.get(f"{base}/billing/reconciliation", headers=owner_h).json()
    assert recon["total_invoiced"] == "945.00"
    assert recon["total_collected"] == "945.00"
    assert recon["total_refunded"] == "100.00"

    closing = client.post(
        f"{base}/billing/cash-closing",
        headers=owner_h,
        json={"actual_cash": "395.00", "notes": "Short 5"},
    )
    assert closing.status_code == 201
    assert closing.json()["expected_cash"] == "400.00"
    assert closing.json()["discrepancy"] == "-5.00"
