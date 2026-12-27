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

from app.core.config import Settings
from app.core.database import get_db
from app.core.rate_limit import reset_in_memory_rate_limits
from app.core.security import hash_password
from app.main import create_app
from app.models import Base, Branch, Restaurant, User, UserBranchAssignment, UserRole
from app.modules.auth.service import create_password_reset


@pytest.fixture
def test_env() -> Generator[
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
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)

    db = testing_session()
    rest_a = Restaurant(name="Spice Courtyard", slug="spice-courtyard")
    rest_b = Restaurant(name="Harbor Bistro", slug="harbor-bistro")
    db.add_all([rest_a, rest_b])
    db.flush()

    branch_a1 = Branch(restaurant_id=rest_a.id, name="Main Branch", code="MAIN")
    branch_b1 = Branch(restaurant_id=rest_b.id, name="Harbor Main", code="HMAIN")
    db.add_all([branch_a1, branch_b1])
    db.flush()

    super_admin = User(
        email="superadmin@techmasters.in",
        full_name="Platform Admin",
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
    owner_b = User(
        email="owner.b@dineos.in",
        full_name="Owner B",
        password_hash=hash_password("StrongPass123"),
        role=UserRole.OWNER,
        restaurant_id=rest_b.id,
    )
    db.add_all([super_admin, owner_a, manager_a, waiter_a, owner_b])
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
        "branch_b1": branch_b1.id,
        "super_admin": super_admin.id,
        "owner_a": owner_a.id,
        "manager_a": manager_a.id,
        "waiter_a": waiter_a.id,
        "owner_b": owner_b.id,
    }
    db.close()

    def override_get_db() -> Generator[Session, None, None]:
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, testing_session, ids
    app.dependency_overrides.clear()
    engine.dispose()


def _login(client: TestClient, email: str, password: str = "StrongPass123") -> dict[str, object]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_login_me_and_logout_revokes_access(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, _ids = test_env
    data = _login(client, "owner.a@dineos.in")
    token = str(data["access_token"])
    assert data["user"]["role"] == "OWNER"
    assert "dineos_refresh_token" in client.cookies

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "owner.a@dineos.in"

    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200

    # Access token tied to the revoked session must be rejected immediately.
    after_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert after_logout.status_code == 401


def test_failed_logins_lock_account_and_record_history(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, _ids = test_env
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "waiter.a@dineos.in", "password": "WrongPassword9"},
        )
        assert res.status_code == 401

    locked_res = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter.a@dineos.in", "password": "StrongPass123"},
    )
    assert locked_res.status_code == 423
    assert locked_res.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Owner A sees tenant login history including the lockout event.
    owner_token = str(_login(client, "owner.a@dineos.in")["access_token"])
    history_res = client.get(
        "/api/v1/auth/login-history",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert history_res.status_code == 200
    reasons = [row["failure_reason"] for row in history_res.json()]
    assert "account_locked" in reasons


def test_refresh_token_rotation_and_reuse_detection(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, _ids = test_env
    _login(client, "owner.a@dineos.in")
    first_refresh = client.cookies.get("dineos_refresh_token")
    assert first_refresh is not None

    rotate_res = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    # Note: cookie takes precedence, so first call rotates the original cookie.
    assert rotate_res.status_code == 200
    second_refresh = client.cookies.get("dineos_refresh_token")
    assert second_refresh is not None
    assert second_refresh != first_refresh

    # Replaying the revoked first refresh token must trigger reuse detection and revoke family.
    client.cookies.clear()
    reuse_res = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert reuse_res.status_code == 401
    assert reuse_res.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # Second token in the same family must now also be invalidated.
    follow_res = client.post("/api/v1/auth/refresh", json={"refresh_token": second_refresh})
    assert follow_res.status_code == 401


def test_forgot_and_reset_password_revokes_existing_sessions(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, session_factory, _ids = test_env
    old_token = str(_login(client, "manager.a@dineos.in")["access_token"])

    # Non-existent email returns same generic message (no enumeration).
    anon_res = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert anon_res.status_code == 200

    with session_factory() as db:
        raw_reset = create_password_reset(db, email="manager.a@dineos.in", ip_address="127.0.0.1")
        assert raw_reset is not None

    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset, "new_password": "NewStrongPass456"},
    )
    assert reset_res.status_code == 200

    # Reusing the reset token must fail.
    reuse_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset, "new_password": "AnotherPass789"},
    )
    assert reuse_reset.status_code == 400

    # Existing session must be revoked.
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert me_res.status_code == 401

    # Sign in succeeds with the new password.
    _login(client, "manager.a@dineos.in", "NewStrongPass456")


def test_rbac_hierarchy_and_cross_tenant_isolation(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, ids = test_env

    waiter_token = str(_login(client, "waiter.a@dineos.in")["access_token"])
    # Waiter cannot list or create users.
    assert (
        client.get("/api/v1/users", headers={"Authorization": f"Bearer {waiter_token}"}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {waiter_token}"},
            json={
                "email": "hack@dineos.in",
                "full_name": "Unauthorized",
                "password": "StrongPass123",
                "role": "WAITER",
            },
        ).status_code
        == 403
    )

    manager_token = str(_login(client, "manager.a@dineos.in")["access_token"])
    # Manager cannot create another manager or owner.
    assert (
        client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {manager_token}"},
            json={
                "email": "mgr2@dineos.in",
                "full_name": "Second Manager",
                "password": "StrongPass123",
                "role": "MANAGER",
            },
        ).status_code
        == 403
    )
    # Manager can create a waiter inside their own assigned branch.
    ok_waiter = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "email": "waiter.a2@dineos.in",
            "full_name": "Waiter A2",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [str(ids["branch_a1"])],
        },
    )
    assert ok_waiter.status_code == 201

    owner_a_token = str(_login(client, "owner.a@dineos.in")["access_token"])
    # Owner A cannot see Owner B in list.
    users_a = client.get("/api/v1/users", headers={"Authorization": f"Bearer {owner_a_token}"})
    assert users_a.status_code == 200
    emails_a = {u["email"] for u in users_a.json()}
    assert "owner.b@dineos.in" not in emails_a
    assert "superadmin@techmasters.in" not in emails_a

    # Owner A cannot read or suspend Owner B.
    assert (
        client.get(
            f"/api/v1/users/{ids['owner_b']}",
            headers={"Authorization": f"Bearer {owner_a_token}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/users/{ids['owner_b']}/suspend",
            headers={"Authorization": f"Bearer {owner_a_token}"},
        ).status_code
        == 403
    )

    # Owner A cannot assign a branch belonging to Restaurant B.
    bad_branch = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {owner_a_token}"},
        json={
            "email": "badbranch@dineos.in",
            "full_name": "Bad Branch",
            "password": "StrongPass123",
            "role": "WAITER",
            "branch_ids": [str(ids["branch_b1"])],
        },
    )
    assert bad_branch.status_code == 400


def test_suspend_user_revokes_active_sessions(
    test_env: tuple[TestClient, sessionmaker[Session], dict[str, uuid.UUID]],
) -> None:
    client, _sf, ids = test_env
    waiter_token = str(_login(client, "waiter.a@dineos.in")["access_token"])
    owner_token = str(_login(client, "owner.a@dineos.in")["access_token"])

    suspend_res = client.post(
        f"/api/v1/users/{ids['waiter_a']}/suspend",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["is_active"] is False

    # Waiter's existing token must immediately fail.
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {waiter_token}"})
    assert me_res.status_code == 401

    # Waiter cannot log in while suspended.
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "waiter.a@dineos.in", "password": "StrongPass123"},
    )
    assert login_res.status_code == 403


def test_production_requires_strong_jwt_secret_and_secure_cookies() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            debug=False,
            jwt_secret_key="short",
            refresh_cookie_secure=True,
        )
    with pytest.raises(ValueError, match="REFRESH_COOKIE_SECURE"):
        Settings(
            app_env="production",
            debug=False,
            jwt_secret_key="a" * 48,
            refresh_cookie_secure=False,
        )
