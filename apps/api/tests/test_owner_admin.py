import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.foundation import User


@pytest_asyncio.fixture
async def test_app():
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
        yield client, session_factory
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_owner_analytics_reviews_and_super_admin_governance(test_app):
    async_client, session_factory = test_app

    # 1. Onboard Restaurant & place an order + review
    res_a = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Kaveri Kitchen",
                "branch_name": "Main",
                "owner_name": "Sanjay",
                "owner_email": "sanjay@kaveri.in",
                "password": "Password123!",
            },
        )
    ).json()
    owner_headers = {"Authorization": f"Bearer {res_a['access_token']}"}
    branch_id = res_a["branch_ids"][0]
    rest_id = res_a["restaurant_id"]

    table = (
        await async_client.post(
            "/api/v1/tables",
            headers=owner_headers,
            json={"branch_id": branch_id, "table_number": "T-02"},
        )
    ).json()
    qr = table["qr_token"]
    cat = (await async_client.post("/api/v1/menu/categories", headers=owner_headers, json={"name": "South"})).json()
    item = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=owner_headers,
            json={"category_id": cat["id"], "name": "Masala Dosa", "base_price": "180.00"},
        )
    ).json()
    order_res = await async_client.post(
        f"/api/v1/public/qr/{qr}/orders",
        json={"idempotency_key": "ana-order-001", "items": [{"menu_item_id": item["id"], "quantity": 2}]},
    )
    assert order_res.status_code == 201, order_res.text
    rv = await async_client.post(
        f"/api/v1/public/qr/{qr}/reviews",
        json={"rating": 5, "comment": "Crispy dosa!"},
    )
    assert rv.status_code == 201

    # 2. Owner Analytics & CSV Export
    overview = (await async_client.get("/api/v1/analytics/overview", headers=owner_headers)).json()
    assert overview["total_orders"] == 1
    assert overview["total_sales"] == 378.0  # 360 + 5% GST
    assert overview["popular_dishes"][0]["item_name"] == "Masala Dosa"
    assert overview["reviews"][0]["rating"] == 5

    csv_res = await async_client.get("/api/v1/analytics/export/orders.csv", headers=owner_headers)
    assert csv_res.status_code == 200
    assert "Order Number,Status,Subtotal" in csv_res.text

    # 3. Owner cannot access Super Admin portal (403)
    forbidden_admin = await async_client.get("/api/v1/admin/overview", headers=owner_headers)
    assert forbidden_admin.status_code == 403

    # 4. Seed Super Admin & verify governance
    async with session_factory() as s:
        s.add(
            User(
                email="admin@dineos.in",
                full_name="DineOS Admin",
                password_hash=hash_password("AdminPass123!"),
                is_super_admin=True,
            )
        )
        await s.commit()

    admin_login = (
        await async_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@dineos.in", "password": "AdminPass123!"},
        )
    ).json()
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    plan_res = await async_client.post(
        "/api/v1/admin/plans",
        headers=admin_headers,
        json={"name": "Pro", "monthly_price": "2999.00", "max_branches": 5, "max_tables": 50},
    )
    assert plan_res.status_code == 201

    approve = await async_client.patch(
        f"/api/v1/admin/restaurants/{rest_id}/status",
        headers=admin_headers,
        json={"status": "ACTIVE"},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "ACTIVE"

    admin_overview = (await async_client.get("/api/v1/admin/overview", headers=admin_headers)).json()
    assert admin_overview["total_restaurants"] == 1
    assert admin_overview["active_restaurants"] == 1
