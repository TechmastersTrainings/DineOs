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
async def test_cafe_aroma_full_collaborative_acceptance_scenario(async_client: AsyncClient):
    # Setup Restaurant: Cafe Aroma + Waiter + Kitchen + Cashier
    onboard = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Cafe Aroma",
                "branch_name": "Main",
                "owner_name": "Aroma Owner",
                "owner_email": "owner@cafearoma.in",
                "password": "Password123!",
            },
        )
    ).json()
    owner_headers = {"Authorization": f"Bearer {onboard['access_token']}"}
    branch_id = onboard["branch_ids"][0]

    for role, email, name in [
        ("WAITER", "waiter@cafearoma.in", "Waiter Ravi"),
        ("KITCHEN", "kitchen@cafearoma.in", "Chef Aman"),
        ("CASHIER", "cashier@cafearoma.in", "Cashier Neha"),
    ]:
        await async_client.post(
            "/api/v1/staff",
            headers=owner_headers,
            json={
                "full_name": name,
                "email": email,
                "password": "Password123!",
                "role_name": role,
                "branch_ids": [branch_id],
            },
        )

    waiter_headers = {
        "Authorization": f"Bearer {(await async_client.post('/api/v1/auth/login', json={'email': 'waiter@cafearoma.in', 'password': 'Password123!'})).json()['access_token']}"
    }
    kitchen_headers = {
        "Authorization": f"Bearer {(await async_client.post('/api/v1/auth/login', json={'email': 'kitchen@cafearoma.in', 'password': 'Password123!'})).json()['access_token']}"
    }
    cashier_headers = {
        "Authorization": f"Bearer {(await async_client.post('/api/v1/auth/login', json={'email': 'cashier@cafearoma.in', 'password': 'Password123!'})).json()['access_token']}"
    }

    # Table 03 & Menu
    t3 = (
        await async_client.post("/api/v1/tables", headers=owner_headers, json={"branch_id": branch_id, "table_number": "03"})
    ).json()
    qr = t3["qr_token"]
    table_id = t3["id"]

    cat = (await async_client.post("/api/v1/menu/categories", headers=owner_headers, json={"name": "All"})).json()
    biryani = (await async_client.post("/api/v1/menu/items", headers=owner_headers, json={"category_id": cat["id"], "name": "Chicken Biryani", "base_price": "280.00"})).json()
    tikka = (await async_client.post("/api/v1/menu/items", headers=owner_headers, json={"category_id": cat["id"], "name": "Paneer Tikka", "base_price": "240.00"})).json()
    naan = (await async_client.post("/api/v1/menu/items", headers=owner_headers, json={"category_id": cat["id"], "name": "Butter Naan", "base_price": "70.00"})).json()
    drink = (await async_client.post("/api/v1/menu/items", headers=owner_headers, json={"category_id": cat["id"], "name": "Cold Drink", "base_price": "60.00"})).json()

    # Rahul, Priya, Arjun join Table 03 and add to shared cart
    rahul = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={"guest_name": "Rahul"})).json()
    priya = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={"guest_name": "Priya"})).json()
    arjun = (await async_client.post(f"/api/v1/public/qr/{qr}/join", json={"guest_name": "Arjun"})).json()

    await async_client.post(f"/api/v1/public/qr/{qr}/cart/items", headers={"X-Guest-Token": rahul["guest_token"]}, json={"menu_item_id": biryani["id"], "quantity": 1})
    await async_client.post(f"/api/v1/public/qr/{qr}/cart/items", headers={"X-Guest-Token": priya["guest_token"]}, json={"menu_item_id": tikka["id"], "quantity": 1})
    await async_client.post(f"/api/v1/public/qr/{qr}/cart/items", headers={"X-Guest-Token": arjun["guest_token"]}, json={"menu_item_id": naan["id"], "quantity": 2})

    # Waiter opens Table 03, sees Rahul, Priya, Arjun & submits Round 01
    detail = (await async_client.get(f"/api/v1/waiter/tables/{table_id}", headers=waiter_headers)).json()
    assert [g["guest_name"] for g in detail["guests"]] == ["Rahul", "Priya", "Arjun"]
    assert detail["shared_cart"]["item_count"] == 4

    r1 = await async_client.post(
        f"/api/v1/waiter/tables/{table_id}/submit-order",
        headers=waiter_headers,
        json={"idempotency_key": "cafe-aroma-round-01"},
    )
    assert r1.status_code == 201
    assert r1.json()["round_number"] == 1
    order1_id = r1.json()["order_id"]

    # Kitchen receives Table 03 ticket with Round 01, Waiter Ravi, and Guests
    kds1 = (await async_client.get("/api/v1/kds/tickets", headers=kitchen_headers)).json()
    assert len(kds1) == 1
    assert kds1[0]["table_number"] == "03"
    assert kds1[0]["round_number"] == 1
    assert kds1[0]["waiter_name"] == "Waiter Ravi"

    for st in ("ACCEPTED", "PREPARING", "READY"):
        await async_client.post(f"/api/v1/kds/tickets/{order1_id}/transition", headers=kitchen_headers, json={"to_status": st})

    # Waiter marks Round 01 served -> stats increment
    serve_res = await async_client.post(f"/api/v1/waiter/orders/{order1_id}/serve", headers=waiter_headers)
    assert serve_res.status_code == 200

    waiter_ov = (await async_client.get("/api/v1/waiter/overview", headers=waiter_headers)).json()
    assert waiter_ov["my_stats"]["tables_served"] == 1
    assert waiter_ov["my_stats"]["total_amount_made"] > 0

    admin_ov = (await async_client.get("/api/v1/analytics/overview", headers=owner_headers)).json()
    assert admin_ov["waiter_performance"][0]["waiter_name"] == "Waiter Ravi"
    assert admin_ov["waiter_performance"][0]["tables_served"] == 1

    # Customer adds Cold Drink x 2 -> goes into Round 02 pending shared cart; Round 01 stays untouched
    await async_client.post(f"/api/v1/public/qr/{qr}/cart/items", headers={"X-Guest-Token": rahul["guest_token"]}, json={"menu_item_id": drink["id"], "quantity": 2})
    r2 = await async_client.post(
        f"/api/v1/waiter/tables/{table_id}/submit-order",
        headers=waiter_headers,
        json={"idempotency_key": "cafe-aroma-round-02"},
    )
    assert r2.status_code == 201
    assert r2.json()["round_number"] == 2

    kds2 = (await async_client.get("/api/v1/kds/tickets?include_completed=true", headers=kitchen_headers)).json()
    assert len(kds2) == 2

    # Waiter shows Payment QR & collects via UPI -> generates consolidated GST bill (₹819) & closes session
    qr_svg = await async_client.get(f"/api/v1/waiter/tables/{table_id}/payment-qr-svg", headers=waiter_headers)
    assert qr_svg.status_code == 200
    assert "<svg" in qr_svg.text

    bill = (
        await async_client.post(
            f"/api/v1/waiter/tables/{table_id}/collect-payment",
            headers=waiter_headers,
            json={"method": "UPI_COUNTER"},
        )
    ).json()
    assert bill["subtotal_amount"] == 780.0
    assert bill["total_amount"] == 819.0
    assert bill["payment_status"] == "PAID"
