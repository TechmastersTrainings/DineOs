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
async def test_qr_ordering_menu_idempotency_and_isolation(async_client: AsyncClient):
    # Onboard Restaurant A
    res_a = await async_client.post(
        "/api/v1/auth/onboard",
        json={
            "restaurant_name": "Spice Route",
            "branch_name": "Main",
            "owner_name": "Vikram",
            "owner_email": "vikram@spiceroute.in",
            "password": "Password123!",
        },
    )
    assert res_a.status_code == 201
    auth_a = res_a.json()
    headers_a = {"Authorization": f"Bearer {auth_a['access_token']}"}
    branch_id = auth_a["branch_ids"][0]

    # Create Table T-01 and get QR token
    t_res = await async_client.post(
        "/api/v1/tables",
        headers=headers_a,
        json={"branch_id": branch_id, "table_number": "T-01", "zone": "Patio", "capacity": 4},
    )
    assert t_res.status_code == 201
    table_id = t_res.json()["id"]
    old_qr = t_res.json()["qr_token"]

    # Regenerate QR -> old QR must stop working
    regen_res = await async_client.post(f"/api/v1/tables/{table_id}/regenerate-qr", headers=headers_a)
    assert regen_res.status_code == 200
    active_qr = regen_res.json()["qr_token"]
    assert active_qr != old_qr

    old_scan = await async_client.get(f"/api/v1/public/qr/{old_qr}")
    assert old_scan.status_code == 404

    # Create Category & Item with Variant + Modifier
    cat_res = await async_client.post(
        "/api/v1/menu/categories",
        headers=headers_a,
        json={"name": "Starters", "sort_order": 1},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]

    item_res = await async_client.post(
        "/api/v1/menu/items",
        headers=headers_a,
        json={
            "category_id": cat_id,
            "name": "Paneer Tikka",
            "base_price": "300.00",
            "dietary_tag": "VEG",
            "is_bestseller": True,
            "variants": [{"name": "Full", "price_delta": "100.00"}],
            "modifiers": [{"name": "Extra Mint Chutney", "price": "40.00"}],
        },
    )
    assert item_res.status_code == 201

    # Customer scans active QR
    scan = await async_client.get(f"/api/v1/public/qr/{active_qr}")
    assert scan.status_code == 200
    ctx = scan.json()
    assert ctx["table"]["table_number"] == "T-01"
    item = ctx["menu_items"][0]
    variant_id = item["variants"][0]["id"]
    mod_id = item["modifiers"][0]["id"]

    # Place order (300 + 100 + 40) * 2 = 880 subtotal + 44 GST = 924 total
    order_payload = {
        "idempotency_key": "order-idem-key-001",
        "notes": "Serve hot",
        "items": [
            {
                "menu_item_id": item["id"],
                "variant_id": variant_id,
                "modifier_ids": [mod_id],
                "quantity": 2,
                "special_instructions": "Less spicy",
            }
        ],
    }
    o1 = await async_client.post(f"/api/v1/public/qr/{active_qr}/orders", json=order_payload)
    assert o1.status_code == 201
    o1_data = o1.json()
    assert o1_data["subtotal_amount"] == 880.0
    assert o1_data["tax_amount"] == 44.0
    assert o1_data["total_amount"] == 924.0

    # Idempotency check: repeating same key returns exact same order ID
    o2 = await async_client.post(f"/api/v1/public/qr/{active_qr}/orders", json=order_payload)
    assert o2.status_code == 201
    assert o2.json()["id"] == o1_data["id"]

    # Multi-order session check
    o3 = await async_client.post(
        f"/api/v1/public/qr/{active_qr}/orders",
        json={
            "idempotency_key": "order-idem-key-002",
            "items": [{"menu_item_id": item["id"], "quantity": 1}],
        },
    )
    assert o3.status_code == 201
    assert o3.json()["id"] != o1_data["id"]

    scan_after = (await async_client.get(f"/api/v1/public/qr/{active_qr}")).json()
    assert len(scan_after["orders"]) == 2
