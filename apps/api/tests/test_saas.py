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
from app.core.security import hash_password
from app.main import create_app
from app.models import Base, User, UserRole


@pytest.fixture
def phase19_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    reset_in_memory_rate_limits()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    sf = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)

    # Seed one Super Admin account
    with sf() as db:
        admin = User(
            full_name="Techmasters Admin",
            email="superadmin@techmasters.in",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.SUPER_ADMIN,
            restaurant_id=None,
            is_active=True,
        )
        db.add(admin)
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        session = sf()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, sf
    app.dependency_overrides.clear()
    engine.dispose()


def test_saas_plans_subscriptions_metrics_tickets_and_audited_access(
    phase19_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = phase19_env

    # Login as Super Admin
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@techmasters.in", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_h = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Onboard a tenant restaurant
    ob = client.post(
        "/api/v1/auth/onboard-restaurant",
        json={
            "restaurant_name": "Royal Curry",
            "branch_name": "Flagship",
            "owner_full_name": "Vikram Shah",
            "owner_email": "owner@royalcurry.in",
            "owner_password": "StrongPass123",
        },
    )
    assert ob.status_code == 201
    owner_h = {"Authorization": f"Bearer {ob.json()['access_token']}"}
    rest_id = ob.json()["user"]["restaurant_id"]

    # Non-super-admin blocked from /admin/saas/*
    assert client.get("/api/v1/admin/saas/metrics", headers=owner_h).status_code == 403
    assert client.get("/api/v1/admin/saas/plans", headers=owner_h).status_code == 403

    # Create Growth plan
    plan = client.post(
        "/api/v1/admin/saas/plans",
        headers=admin_h,
        json={
            "code": "GROWTH",
            "name": "Growth Plan",
            "monthly_price": "2499.00",
            "annual_price": "24990.00",
            "max_branches": 3,
            "max_users": 25,
            "trial_days": 14,
            "feature_flags": {"ai_assistant": True, "automation_engine": True},
        },
    )
    assert plan.status_code == 201
    plan_id = plan.json()["id"]

    # Assign ACTIVE monthly subscription
    sub = client.put(
        f"/api/v1/admin/saas/restaurants/{rest_id}/subscription",
        headers=admin_h,
        json={"plan_id": plan_id, "status": "ACTIVE", "billing_cycle": "MONTHLY"},
    )
    assert sub.status_code == 200

    # Record payment + block duplicate transaction_ref
    pay = client.post(
        f"/api/v1/admin/saas/restaurants/{rest_id}/payments",
        headers=admin_h,
        json={
            "amount": "2499.00",
            "payment_method": "UPI",
            "transaction_ref": "SAAS-UPI-001",
            "billing_period_label": "2026-12",
        },
    )
    assert pay.status_code == 201
    dup = client.post(
        f"/api/v1/admin/saas/restaurants/{rest_id}/payments",
        headers=admin_h,
        json={
            "amount": "2499.00",
            "payment_method": "UPI",
            "transaction_ref": "SAAS-UPI-001",
        },
    )
    assert dup.status_code == 409

    # Owner raises a support ticket
    tkt = client.post(
        "/api/v1/support/tickets",
        headers=owner_h,
        json={
            "subject": "Need help with GST setting",
            "description": "Please confirm where to update our state code for CGST/SGST.",
            "priority": "HIGH",
        },
    )
    assert tkt.status_code == 201
    tkt_id = tkt.json()["id"]

    # Super Admin checks live MRR/ARR metrics
    metrics = client.get("/api/v1/admin/saas/metrics", headers=admin_h)
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["total_restaurants"] == 1
    assert m["active_subscriptions"] == 1
    assert m["mrr"] == "2499.00"
    assert m["arr"] == "29988.00"
    assert m["total_platform_revenue"] == "2499.00"
    assert m["open_support_tickets"] == 1

    # Usage endpoint reflects live DB counts & plan limits
    usage = client.get(f"/api/v1/admin/saas/restaurants/{rest_id}/usage", headers=admin_h)
    assert usage.status_code == 200
    assert usage.json()["branches_used"] == 1
    assert usage.json()["max_branches"] == 3
    assert usage.json()["feature_flags"]["ai_assistant"] is True

    # Controlled, audited support access session (grant -> revoke)
    sess = client.post(
        "/api/v1/admin/saas/support-access",
        headers=admin_h,
        json={
            "restaurant_id": rest_id,
            "ticket_id": tkt_id,
            "reason": "Investigating GST tax configuration per owner ticket.",
            "duration_minutes": 30,
        },
    )
    assert sess.status_code == 201
    assert sess.json()["status"] == "ACTIVE"
    rev = client.post(
        f"/api/v1/admin/saas/support-access/{sess.json()['id']}/revoke",
        headers=admin_h,
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "REVOKED"

    # Resolve ticket -> open_support_tickets drops to 0
    client.patch(
        f"/api/v1/admin/saas/tickets/{tkt_id}",
        headers=admin_h,
        json={"status": "RESOLVED", "resolution_note": "Guided owner to Settings > Tax."},
    )
    assert (
        client.get("/api/v1/admin/saas/metrics", headers=admin_h).json()["open_support_tickets"]
        == 0
    )

    # Suspend & reactivate restaurant
    susp = client.post(
        f"/api/v1/admin/saas/restaurants/{rest_id}/status",
        headers=admin_h,
        json={"is_active": False, "reason": "Scheduled billing verification hold."},
    )
    assert susp.status_code == 200
    assert susp.json()["is_active"] is False

    # Audit log captures SaaS actions
    logs = client.get("/api/v1/admin/saas/audit-logs", headers=admin_h)
    assert logs.status_code == 200
    actions = {entry["action"] for entry in logs.json()}
    assert "saas.support_access_granted" in actions
    assert "saas.support_access_revoked" in actions
    assert "saas.restaurant_suspended" in actions
