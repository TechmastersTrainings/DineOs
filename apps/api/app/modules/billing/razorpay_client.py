from decimal import Decimal
import hashlib
import hmac

import httpx

from app.core.config import get_settings


def verify_razorpay_payment_signature(
    *,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    secret: str | None = None,
) -> bool:
    """Verify Razorpay Checkout payment signature using constant-time HMAC-SHA256."""
    key_secret = secret if secret is not None else get_settings().razorpay_key_secret
    if not key_secret:
        return False
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    expected = hmac.new(key_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, razorpay_signature)


def verify_razorpay_webhook_signature(
    *,
    raw_body: bytes,
    webhook_signature: str,
    secret: str | None = None,
) -> bool:
    """Verify Razorpay webhook X-Razorpay-Signature header using constant-time HMAC-SHA256."""
    wh_secret = secret if secret is not None else get_settings().razorpay_webhook_secret
    if not wh_secret:
        return False
    expected = hmac.new(wh_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, webhook_signature)


async def create_razorpay_order(*, amount_inr: Decimal, receipt: str) -> dict:
    """Create a Razorpay order via Razorpay Orders API."""
    settings = get_settings()
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise ValueError("Razorpay credentials are not configured")

    paise = int((amount_inr * 100).quantize(Decimal("1")))
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.razorpay_key_id, settings.razorpay_key_secret),
            json={"amount": paise, "currency": "INR", "receipt": receipt},
        )
        res.raise_for_status()
        return res.json()
