import os
import uuid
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
from app.core.security import hash_password
from app.main import create_app
from app.models import Base, Branch, Restaurant, User, UserBranchAssignment, UserRole


@pytest.fixture
def phase2_env() -> Generator[
    tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]], None, None
]:
    reset_in_memory_rate_limits()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    sf = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)

    db = sf()
    rest_a = Restaurant(name="Royal Tandoor", slug="royal-tandoor")
    rest_b = Restaurant(name="Coastal Cafe", slug="coastal-cafe")
    db.add_all([rest_a, rest_b])
    db.flush()

    branch_a1 = Branch(restaurant_id=rest_a.id, name="Main", code="MAIN")
    db.add(branch_a1)
    db.flush()

    admin = User(
        email="admin@techmasters.in",
        full_name="Techmasters Admin",
        password_hash=hash_password("StrongPass123"),
        role=UserRole.SUPER_ADMIN,
        restaurant_id=None,
    )
    owner_a = User(
        email="owner.a@dineos.in",
        full_name="Owner A",
        password_hash=hash_password("StrongPass123"),
        role=UserRole.OWNER,
        restaurant_id=rest_a.id,
    )
    manager_a = User(
        email="manager.a@dineos.in",
        full_name="Manager A",
        password_hash=hash_password("StrongPass123"),
        role=UserRole.MANAGER,
        restaurant_id=rest_a.id,
    )
    waiter_a = User(
        email="waiter.a@dineos.in",
        full_name="Waiter A",
        password_hash=hash_password("StrongPass123"),
        role=UserRole.WAITER,
        restaurant_id=rest_a.id,
    )
    db.add_all([admin, owner_a, manager_a, waiter_a])
    db.flush()
    db.add(
        UserBranchAssignment(
            user_id=manager_a.id,
            branch_id=branch_a1.id,
            restaurant_id=rest_a.id,
        )
    )
    db.commit()
    ids = {
        "rest_a": rest_a.id,
        "rest_b": rest_b.id,
        "branch_a1": branch_a1.id,
    }
    db.close()

    def override_get_db() -> Generator[Session, None, None]:
        session = sf()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, sf, ids
    app.dependency_overrides.clear()
    engine.dispose()


def _auth_header(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_super_admin_onboards_and_suspends_restaurant(
    phase2_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, _ids = phase2_env
    admin_h = _auth_header(client, "admin@techmasters.in")
    owner_h = _auth_header(client, "owner.a@dineos.in")

    # Owner cannot onboard new restaurants
    assert (
        client.post(
            "/api/v1/restaurants",
            headers=owner_h,
            json={"name": "Unauthorized Rest"},
        ).status_code
        == 403
    )

    create_res = client.post(
        "/api/v1/restaurants",
        headers=admin_h,
        json={"name": "Banyan Kitchen", "city": "Pune", "timezone": "Asia/Kolkata"},
    )
    assert create_res.status_code == 201
    rest_id = create_res.json()["id"]
    assert create_res.json()["slug"] == "banyan-kitchen"

    suspend_res = client.post(f"/api/v1/restaurants/{rest_id}/suspend", headers=admin_h)
    assert suspend_res.status_code == 200
    assert suspend_res.json()["is_active"] is False


def test_owner_configures_gst_tax_service_charge_and_tenant_isolation(
    phase2_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, ids = phase2_env
    owner_h = _auth_header(client, "owner.a@dineos.in")

    # Cross-tenant access must be blocked
    assert client.get(f"/api/v1/restaurants/{ids['rest_b']}", headers=owner_h).status_code == 403
    assert (
        client.patch(
            f"/api/v1/restaurants/{ids['rest_b']}",
            headers=owner_h,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )

    # Invalid GSTIN rejected
    bad_gst = client.patch(
        f"/api/v1/restaurants/{ids['rest_a']}",
        headers=owner_h,
        json={"gstin": "INVALID123"},
    )
    assert bad_gst.status_code == 422

    # Invalid timezone rejected
    bad_tz = client.patch(
        f"/api/v1/restaurants/{ids['rest_a']}",
        headers=owner_h,
        json={"timezone": "Mars/Olympus"},
    )
    assert bad_tz.status_code == 422

    ok = client.patch(
        f"/api/v1/restaurants/{ids['rest_a']}",
        headers=owner_h,
        json={
            "legal_name": "Royal Tandoor Hospitality LLP",
            "gst_registered": True,
            "gstin": "27AABCU9603R1ZM",
            "gst_state_code": "27",
            "service_charge_enabled": True,
            "service_charge_percent": "5.00",
            "cgst_percent": "2.50",
            "sgst_percent": "2.50",
            "order_number_prefix": "RT",
        },
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["gstin"] == "27AABCU9603R1ZM"
    assert body["service_charge_percent"] == "5.00"
    assert body["order_number_prefix"] == "RT"


def test_branch_hours_holidays_and_floors_workflow(
    phase2_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, ids = phase2_env
    owner_h = _auth_header(client, "owner.a@dineos.in")
    manager_h = _auth_header(client, "manager.a@dineos.in")
    waiter_h = _auth_header(client, "waiter.a@dineos.in")

    # Owner creates a second branch
    b2 = client.post(
        f"/api/v1/restaurants/{ids['rest_a']}/branches",
        headers=owner_h,
        json={"name": "Westside", "code": "west", "city": "Mumbai", "seating_capacity": 60},
    )
    assert b2.status_code == 201
    b2_id = b2.json()["id"]
    assert b2.json()["code"] == "WEST"

    # Duplicate code rejected
    assert (
        client.post(
            f"/api/v1/restaurants/{ids['rest_a']}/branches",
            headers=owner_h,
            json={"name": "Westside Copy", "code": "WEST"},
        ).status_code
        == 409
    )

    # Manager only sees assigned branch (branch_a1), not unassigned branch (b2)
    mgr_branches = client.get(
        f"/api/v1/restaurants/{ids['rest_a']}/branches",
        headers=manager_h,
    )
    assert mgr_branches.status_code == 200
    assert [b["id"] for b in mgr_branches.json()] == [str(ids["branch_a1"])]

    # Waiter cannot configure business hours or floors
    assert (
        client.post(
            f"/api/v1/restaurants/{ids['rest_a']}/branches/{ids['branch_a1']}/floors",
            headers=waiter_h,
            json={"name": "Ground Floor"},
        ).status_code
        == 403
    )

    # Manager sets business hours for assigned branch
    hours_res = client.put(
        f"/api/v1/restaurants/{ids['rest_a']}/branches/{ids['branch_a1']}/hours",
        headers=manager_h,
        json={
            "hours": [
                {"day_of_week": 0, "open_time": "11:00", "close_time": "23:00", "is_closed": False},
                {"day_of_week": 1, "is_closed": True},
            ]
        },
    )
    assert hours_res.status_code == 200
    assert len(hours_res.json()) == 2

    # Manager adds & removes holiday
    hol_res = client.post(
        f"/api/v1/restaurants/{ids['rest_a']}/branches/{ids['branch_a1']}/holidays",
        headers=manager_h,
        json={"holiday_date": "2026-12-25", "name": "Christmas", "is_closed": True},
    )
    assert hol_res.status_code == 201
    hol_id = hol_res.json()["id"]
    assert (
        client.delete(
            f"/api/v1/restaurants/{ids['rest_a']}/branches/{ids['branch_a1']}/holidays/{hol_id}",
            headers=manager_h,
        ).status_code
        == 200
    )

    # Owner creates floor on unassigned branch b2
    floor_res = client.post(
        f"/api/v1/restaurants/{ids['rest_a']}/branches/{b2_id}/floors",
        headers=owner_h,
        json={"name": "Rooftop", "floor_number": 3, "seating_capacity": 32},
    )
    assert floor_res.status_code == 201
    assert floor_res.json()["name"] == "Rooftop"
