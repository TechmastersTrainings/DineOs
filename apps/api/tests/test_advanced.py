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
async def test_inventory_stock_movements_and_coupon_billing(async_client: AsyncClient):
    res_a = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Urban Tadka",
                "branch_name": "Main",
                "owner_name": "Kabir",
                "owner_email": "kabir@urbantadka.in",
                "password": "Password123!",
            },
        )
    ).json()
    headers = {"Authorization": f"Bearer {res_a['access_token']}"}
    branch_id = res_a["branch_ids"][0]

    # Inventory item + adjustment + negative guard
    inv_item = (
        await async_client.post(
            "/api/v1/inventory",
            headers=headers,
            json={
                "branch_id": branch_id,
                "name": "Paneer Block",
                "sku": "ING-PAN-01",
                "unit": "kg",
                "quantity": "10.0",
                "reorder_level": "4.0",
            },
        )
    ).json()

    adj = (
        await async_client.post(
            f"/api/v1/inventory/{inv_item['id']}/adjust",
            headers=headers,
            json={"delta": "-7.0", "reason": "ORDER_DEDUCTION"},
        )
    ).json()
    assert adj["quantity"] == 3.0
    assert adj["low_stock"] is True

    neg = await async_client.post(
        f"/api/v1/inventory/{inv_item['id']}/adjust",
        headers=headers,
        json={"delta": "-5.0", "reason": "WASTAGE"},
    )
    assert neg.status_code == 400

    # Create 10% Coupon and apply to invoice
    c_res = await async_client.post(
        "/api/v1/promotions/coupons",
        headers=headers,
        json={"code": "SAVE10", "discount_type": "PERCENT", "discount_value": "10.00", "min_order_amount": "100.00"},
    )
    assert c_res.status_code == 201

    table = (
        await async_client.post("/api/v1/tables", headers=headers, json={"branch_id": branch_id, "table_number": "T-1"})
    ).json()
    cat = (await async_client.post("/api/v1/menu/categories", headers=headers, json={"name": "Mains"})).json()
    dish = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={"category_id": cat["id"], "name": "Thali", "base_price": "500.00"},
        )
    ).json()
    await async_client.post(
        f"/api/v1/public/qr/{table['qr_token']}/orders",
        json={"idempotency_key": "promo-order-001", "items": [{"menu_item_id": dish["id"], "quantity": 1}]},
    )

    sessions = (await async_client.get("/api/v1/billing/open-sessions", headers=headers)).json()
    inv = (
        await async_client.post(
            "/api/v1/billing/invoices",
            headers=headers,
            json={"table_session_id": sessions[0]["session_id"], "coupon_code": "SAVE10"},
        )
    ).json()
    assert inv["subtotal_amount"] == 500.0
    assert inv["discount_amount"] == 50.0
    assert inv["total_amount"] == 472.5  # (500 - 50) * 1.05
