import hashlib
import hmac
import json

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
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
async def test_billing_split_payments_razorpay_hmac_and_refund_rbac(async_client: AsyncClient):
    # Onboard Restaurant A
    res_a = (
        await async_client.post(
            "/api/v1/auth/onboard",
            json={
                "restaurant_name": "Bistro Nine",
                "branch_name": "Main",
                "owner_name": "Ananya",
                "owner_email": "ananya@bistro9.in",
                "password": "Password123!",
            },
        )
    ).json()
    owner_headers = {"Authorization": f"Bearer {res_a['access_token']}"}
    branch_id = res_a["branch_ids"][0]

    # Create Cashier user
    await async_client.post(
        "/api/v1/staff",
        headers=owner_headers,
        json={
            "full_name": "Dev Cashier",
            "email": "cashier@bistro9.in",
            "password": "Password123!",
            "role_name": "CASHIER",
            "branch_ids": [branch_id],
        },
    )
    cashier_login = (
        await async_client.post(
            "/api/v1/auth/login",
            json={"email": "cashier@bistro9.in", "password": "Password123!"},
        )
    ).json()
    cashier_headers = {"Authorization": f"Bearer {cashier_login['access_token']}"}

    # Setup table, menu item, and customer order (₹400.00)
    table = (
        await async_client.post(
            "/api/v1/tables",
            headers=owner_headers,
            json={"branch_id": branch_id, "table_number": "T-10"},
        )
    ).json()
    qr = table["qr_token"]
    cat = (await async_client.post("/api/v1/menu/categories", headers=owner_headers, json={"name": "Mains"})).json()
    item = (
        await async_client.post(
            "/api/v1/menu/items",
            headers=owner_headers,
            json={"category_id": cat["id"], "name": "Pasta", "base_price": "400.00"},
        )
    ).json()
    await async_client.post(
        f"/api/v1/public/qr/{qr}/orders",
        json={"idempotency_key": "bill-order-001", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
    )

    # Cashier lists open sessions & generates GST invoice
    sessions = (await async_client.get("/api/v1/billing/open-sessions", headers=cashier_headers)).json()
    assert len(sessions) == 1
    session_id = sessions[0]["session_id"]

    inv = (
        await async_client.post(
            "/api/v1/billing/invoices",
            headers=cashier_headers,
            json={"table_session_id": session_id, "discount_amount": "0.00"},
        )
    ).json()
    assert inv["subtotal_amount"] == 400.0
    assert inv["cgst_amount"] == 10.0
    assert inv["sgst_amount"] == 10.0
    assert inv["total_amount"] == 420.0
    inv_id = inv["id"]

    # Partial Cash payment (₹200) + Idempotency check
    p1 = (
        await async_client.post(
            f"/api/v1/billing/invoices/{inv_id}/payments",
            headers=cashier_headers,
            json={"method": "CASH", "amount": "200.00", "idempotency_key": "pay-idem-1"},
        )
    ).json()
    assert p1["invoice_status"] == "PARTIALLY_PAID"
    assert p1["balance_due"] == 220.0

    p1_dup = (
        await async_client.post(
            f"/api/v1/billing/invoices/{inv_id}/payments",
            headers=cashier_headers,
            json={"method": "CASH", "amount": "200.00", "idempotency_key": "pay-idem-1"},
        )
    ).json()
    assert p1_dup["payment_id"] == p1["payment_id"]

    # Remaining UPI Counter payment (₹220) -> closes session
    p2 = (
        await async_client.post(
            f"/api/v1/billing/invoices/{inv_id}/payments",
            headers=cashier_headers,
            json={"method": "UPI_COUNTER", "amount": "220.00", "idempotency_key": "pay-idem-2"},
        )
    ).json()
    assert p2["invoice_status"] == "PAID"
    assert p2["balance_due"] == 0.0

    # Cashier cannot issue refund (403); Owner can
    bad_ref = await async_client.post(
        f"/api/v1/billing/payments/{p1['payment_id']}/refund",
        headers=cashier_headers,
        json={"amount": "100.00", "reason": "Wrong item"},
    )
    assert bad_ref.status_code == 403

    good_ref = await async_client.post(
        f"/api/v1/billing/payments/{p1['payment_id']}/refund",
        headers=owner_headers,
        json={"amount": "200.00", "reason": "Customer goodwill"},
    )
    assert good_ref.status_code == 201

    # Closing report
    report = (await async_client.get("/api/v1/billing/closing-report", headers=owner_headers)).json()
    assert report["total_collected"] == 420.0
    assert report["total_refunded"] == 200.0
    assert report["net_revenue"] == 220.0

    # Razorpay webhook signature verification
    settings = get_settings()
    settings.razorpay_webhook_secret = "whsec_test_123"
    wh_body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_x", "order_id": "order_nonexistent"}}}}).encode()
    sig = hmac.new(b"whsec_test_123", wh_body, hashlib.sha256).hexdigest()

    bad_wh = await async_client.post("/api/v1/billing/webhooks/razorpay", content=wh_body, headers={"X-Razorpay-Signature": "bad"})
    assert bad_wh.status_code == 400
    ok_wh = await async_client.post("/api/v1/billing/webhooks/razorpay", content=wh_body, headers={"X-Razorpay-Signature": sig})
    assert ok_wh.status_code == 200
