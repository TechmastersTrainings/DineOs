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
def phase10_env() -> Generator[TestClient, None, None]:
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


def test_supplier_po_approval_grn_payment_and_suggestions(phase10_env: TestClient) -> None:
    client = phase10_env
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Harvest Kitchen",
            "branch_name": "Main",
            "owner_full_name": "Dev Mehta",
            "owner_email": "owner@harvest.in",
            "owner_password": "StrongPass123",
        },
    )
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]
    branch_id = ob.json()["user"]["branch_ids"][0]
    base = f"/api/v1/restaurants/{rest_id}/branches/{branch_id}"

    # Create supplier
    sup = client.post(
        f"/api/v1/restaurants/{rest_id}/suppliers",
        headers=owner_h,
        json={"name": "Metro Agro Foods", "phone": "+919900011223"},
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    # Create low-stock ingredient (2 kg <= 5 kg min)
    ing_id = client.post(
        f"{base}/inventory/ingredients",
        headers=owner_h,
        json={
            "name": "Rice",
            "unit": "kg",
            "opening_stock": "2.000",
            "min_stock_level": "5.000",
            "unit_cost": "60.00",
        },
    ).json()["id"]

    # Reorder suggestions recommend 8.000 kg (target 10 - current 2)
    sug = client.get(f"{base}/purchases/suggestions", headers=owner_h).json()
    assert len(sug) == 1
    assert sug[0]["suggested_quantity"] == "8.000"

    # Create PO for 10 kg @ 65.00 = 650.00
    po = client.post(
        f"{base}/purchases",
        headers=owner_h,
        json={
            "supplier_id": sup_id,
            "items": [
                {"ingredient_id": ing_id, "quantity_ordered": "10.000", "unit_cost": "65.00"}
            ],
        },
    )
    assert po.status_code == 201
    po_id = po.json()["id"]
    assert po.json()["total_amount"] == "650.00"
    assert po.json()["status"] == "PENDING_APPROVAL"

    # Approve -> Receive GRN -> Stock increases from 2 to 12 kg
    assert (
        client.post(f"{base}/purchases/{po_id}/approve", headers=owner_h).json()["status"]
        == "APPROVED"
    )
    rec = client.post(
        f"{base}/purchases/{po_id}/receive",
        headers=owner_h,
        json={"invoice_number": "SUP-INV-101"},
    )
    assert rec.status_code == 200
    assert rec.json()["status"] == "RECEIVED"
    ings = client.get(f"{base}/inventory/ingredients", headers=owner_h).json()
    assert ings[0]["current_stock"] == "12.000"
    assert ings[0]["unit_cost"] == "65.00"

    # Pay supplier in full
    paid = client.post(
        f"{base}/purchases/{po_id}/pay",
        headers=owner_h,
        json={"amount": "650.00"},
    )
    assert paid.status_code == 200
    assert paid.json()["payment_status"] == "PAID"
