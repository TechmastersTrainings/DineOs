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
def phase15_env() -> Generator[TestClient, None, None]:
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


def test_sales_report_branch_comparison_and_csv_formula_protection(
    phase15_env: TestClient,
) -> None:
    client = phase15_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Metrics Diner",
            "branch_name": "Main",
            "owner_full_name": "Arjun Nair",
            "owner_email": "owner@metricsdiner.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create item with leading '=' to verify CSV formula injection neutralization
    cat_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/categories",
        headers=owner_h,
        json={"name": "Combos"},
    ).json()["id"]
    item_id = client.post(
        f"/api/v1/restaurants/{rest_id}/menu/items",
        headers=owner_h,
        json={"category_id": cat_id, "name": "=HYPERLINK(bad)", "base_price": "250.00"},
    ).json()["id"]
    order_id = client.post(
        f"{base}/orders",
        headers=owner_h,
        json={"items": [{"menu_item_id": item_id, "quantity": 2}]},
    ).json()["id"]
    inv_id = client.post(
        f"{base}/billing/invoices",
        headers=owner_h,
        json={"order_id": order_id},
    ).json()["id"]
    client.post(
        f"{base}/billing/invoices/{inv_id}/payments",
        headers=owner_h,
        json={"method": "CARD", "amount": "525.00", "transaction_ref": "CARD-REP-001"},
    )

    rep = client.get(f"/api/v1/restaurants/{rest_id}/reports/sales", headers=owner_h)
    assert rep.status_code == 200
    body = rep.json()
    assert body["total_orders"] == 1
    assert body["completed_orders"] == 1
    assert body["gross_revenue"] == "500.00"
    assert body["best_selling_items"][0]["quantity_sold"] == 2
    assert len(body["branch_comparison"]) == 1

    csv_res = client.get(
        f"/api/v1/restaurants/{rest_id}/reports/sales/export-csv",
        headers=owner_h,
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    # Formula injection neutralized with leading single quote
    assert "'=HYPERLINK(bad)" in csv_res.text
