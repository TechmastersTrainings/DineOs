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
async def test_kds_waiter_service_requests_and_isolation(async_client: AsyncClient):
    # Onboard Restaurant A & B
    res_a = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Olive Bistro",
                "branch_name": "Main",
                "owner_name": "Meera",
                "owner_email": "meera@olive.in",
                "password": "Password123!",
            },
        )
    ).json()
    headers_a = {"Authorization": f"Bearer {res_a['access_token']}"}
    branch_a = res_a["branch_ids"][0]

    res_b = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Other Place",
                "branch_name": "Main",
                "owner_name": "Raj",
                "owner_email": "raj@other.in",
                "password": "Password123!",
            },
        )
    ).json()
    headers_b = {"Authorization": f"Bearer {res_b['access_token']}"}

    # Create table, category, item
    t_res = (
        await async_client.post(
            "/api/v1/tables",
            headers=headers_a,
            json={"branch_id": branch_a, "table_number": "T-05"},
        )
    ).json()
    qr = t_res["qr_token"]

    cat = (await async_client.post("/api/v1/menu/categories", headers=headers_a, json={"name": "Mains"})).json()
    item = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=headers_a,
            json={"category_id": cat["id"], "name": "Dal Makhani", "base_price": "360.00"},
        )
    ).json()

    # Customer places order
    order = (
        await async_client.post(
            f"/api/v1/public/qr/{qr}/orders",
            json={"idempotency_key": "ops-test-001", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
        )
    ).json()
    order_id = order["id"]

    # KDS sees ticket
    kds_tickets = (await async_client.get("/api/v1/kds/tickets", headers=headers_a)).json()
    assert len(kds_tickets) == 1
    assert kds_tickets[0]["order_id"] == order_id
    assert kds_tickets[0]["status"] == "PENDING"

    # Invalid skip transition PENDING -> READY must fail (400)
    bad = await async_client.post(
        f"/api/v1/kds/tickets/{order_id}/transition",
        headers=headers_a,
        json={"to_status": "READY"},
    )
    assert bad.status_code == 400

    # Valid KDS transitions: PENDING -> ACCEPTED -> PREPARING -> READY
    for nxt in ("ACCEPTED", "PREPARING", "READY"):
        tr = await async_client.post(
            f"/api/v1/kds/tickets/{order_id}/transition",
            headers=headers_a,
            json={"to_status": nxt},
        )
        assert tr.status_code == 200
        assert tr.json()["status"] == nxt

    # Customer calls waiter & requests bill
    sr = await async_client.post(
        f"/api/v1/public/qr/{qr}/service-requests",
        json={"request_type": "WAITER_CALL", "message": "Extra napkins"},
    )
    assert sr.status_code == 201
    req_id = sr.json()["id"]

    # Waiter sees ready order & open service request
    overview = (await async_client.get("/api/v1/waiter/overview", headers=headers_a)).json()
    assert len(overview["ready_orders"]) == 1
    assert len(overview["service_requests"]) == 1

    # Tenant isolation: Restaurant B cannot serve or resolve Restaurant A's records
    cross_serve = await async_client.post(f"/api/v1/waiter/orders/{order_id}/serve", headers=headers_b)
    assert cross_serve.status_code == 404
    cross_resolve = await async_client.post(f"/api/v1/waiter/requests/{req_id}/resolve", headers=headers_b)
    assert cross_resolve.status_code == 404

    # Waiter serves order & resolves request
    served = await async_client.post(f"/api/v1/waiter/orders/{order_id}/serve", headers=headers_a)
    assert served.status_code == 200
    assert served.json()["status"] == "SERVED"

    resolved = await async_client.post(f"/api/v1/waiter/requests/{req_id}/resolve", headers=headers_a)
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
