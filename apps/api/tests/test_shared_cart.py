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
async def test_multi_guest_shared_cart_does_not_create_kitchen_ticket(async_client: AsyncClient):
    res = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Cafe Aroma",
                "branch_name": "Main",
                "owner_name": "Owner",
                "owner_email": "owner@cafearoma.in",
                "password": "Password123!",
            },
        )
    ).json()
    headers = {"Authorization": f"Bearer {res['access_token']}"}
    branch_id = res["branch_ids"][0]

    table = (
        await async_client.post("/api/v1/tables", headers=headers, json={"branch_id": branch_id, "table_number": "03"})
    ).json()
    qr = table["qr_token"]

    cat = (await async_client.post("/api/v1/menu/categories", headers=headers, json={"name": "Mains"})).json()
    biryani = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={"category_id": cat["id"], "name": "Chicken Biryani", "base_price": "280.00"},
        )
    ).json()
    tikka = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={"category_id": cat["id"], "name": "Paneer Tikka", "base_price": "240.00"},
        )
    ).json()

    # Rahul, Priya, and an anonymous guest join Table 03
    j1 = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={"guest_name": "Rahul"})).json()
    j2 = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={"guest_name": "Priya"})).json()
    j3 = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={})).json()
    assert j3["guest_name"] == "Guest 3"

    # Rahul adds Biryani, Priya adds Tikka
    await async_client.post(
        f"/api/v1/public/qr/{qr}/cart/items",
        headers={"X-Guest-Token": j1["guest_token"]},
        json={"menu_item_id": biryani["id"], "quantity": 1},
    )
    cart = (
        await async_client.post(
            f"/api/v1/public/qr/{qr}/cart/items",
            headers={"X-Guest-Token": j2["guest_token"]},
            json={"menu_item_id": tikka["id"], "quantity": 2},
        )
    ).json()
    assert cart["item_count"] == 3
    assert [i["added_by_name"] for i in cart["items"]] == ["Rahul", "Priya"]

    # Kitchen must still have ZERO tickets (waiter has not submitted yet!)
    kds = (await async_client.get("/api/v1/kds/tickets", headers=headers)).json()
    assert len(kds) == 0
