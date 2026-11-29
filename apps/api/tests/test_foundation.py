import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.main import app


@pytest_asyncio.fixture
async def async_client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_health_live(async_client: AsyncClient):
    res = await async_client.get("/health/live")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_onboarding_login_refresh_and_tenant_isolation(async_client: AsyncClient):
    # 1. Onboard Restaurant A
    onboard_a = await async_client.post(
        "/api/v1/auth/onboard",
        json={
            "restaurant_name": "Saffron & Stone",
            "branch_name": "Indiranagar",
            "branch_city": "Bengaluru",
            "owner_name": "Aarav Mehta",
            "owner_email": "aarav@saffron.in",
            "password": "StrongPassword123!",
        },
    )
    assert onboard_a.status_code == 201
    data_a = onboard_a.json()
    assert data_a["role"] == "OWNER"
    token_a = data_a["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Onboard Restaurant B
    onboard_b = await async_client.post(
        "/api/v1/auth/onboard",
        json={
            "restaurant_name": "Coastal Curry",
            "branch_name": "Bandra",
            "branch_city": "Mumbai",
            "owner_name": "Riya Nair",
            "owner_email": "riya@coastal.in",
            "password": "StrongPassword123!",
        },
    )
    assert onboard_b.status_code == 201
    token_b = onboard_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. Restaurant A creates a branch and a waiter
    br_a = await async_client.post(
        "/api/v1/restaurants/branches",
        headers=headers_a,
        json={"name": "Koramangala", "code": "KRM", "city": "Bengaluru"},
    )
    assert br_a.status_code == 201
    branch_a_id = br_a.json()["id"]

    st_a = await async_client.post(
        "/api/v1/staff",
        headers=headers_a,
        json={
            "full_name": "Kiran Waiter",
            "email": "kiran@saffron.in",
            "password": "WaiterPass123!",
            "role_name": "WAITER",
            "branch_ids": [branch_a_id],
        },
    )
    assert st_a.status_code == 201
    assert st_a.json()["role"] == "WAITER"

    # 4. Tenant Isolation: Restaurant B cannot see or modify Restaurant A's branches or staff
    branches_b = (await async_client.get("/api/v1/restaurants/branches", headers=headers_b)).json()
    assert all(b["code"] != "KRM" for b in branches_b)

    patch_cross = await async_client.patch(
        f"/api/v1/restaurants/branches/{branch_a_id}",
        headers=headers_b,
        json={"name": "Hacked Branch"},
    )
    assert patch_cross.status_code == 404

    staff_b = (await async_client.get("/api/v1/staff", headers=headers_b)).json()
    assert all(s["email"] != "kiran@saffron.in" for s in staff_b)

    # 5. Portal login isolation & RBAC Enforcement:
    # Waiter cannot log into ADMIN portal (403) and must use WAITER portal (200)
    waiter_admin_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "kiran@saffron.in", "password": "WaiterPass123!", "portal": "ADMIN"},
    )
    assert waiter_admin_login.status_code == 403

    waiter_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "kiran@saffron.in", "password": "WaiterPass123!", "portal": "WAITER"},
    )
    assert waiter_login.status_code == 200
    waiter_headers = {"Authorization": f"Bearer {waiter_login.json()['access_token']}"}
    forbidden_branch = await async_client.post(
        "/api/v1/restaurants/branches",
        headers=waiter_headers,
        json={"name": "Unauthorized", "code": "UNAUTH"},
    )
    assert forbidden_branch.status_code == 403

    # 6. Refresh token rotation
    refresh_res = await async_client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()
