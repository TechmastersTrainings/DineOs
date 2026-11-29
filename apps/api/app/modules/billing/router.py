from datetime import UTC, datetime
from decimal import Decimal
import json
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.advanced import Coupon
from app.models.billing import Invoice, Payment, Refund
from app.models.collaborative import TableSessionPayment
from app.models.ordering import DiningTable, Order, TableSession
from app.modules.audit.service import record_audit_log
from app.modules.billing.razorpay_client import (
    create_razorpay_order,
    verify_razorpay_payment_signature,
    verify_razorpay_webhook_signature,
)
from app.modules.realtime.hub import hub

router = APIRouter(prefix="/billing", tags=["Billing, POS & Payments"])
HALF_GST_RATE = Decimal("0.025")


class InvoiceCreate(BaseModel):
    table_session_id: uuid.UUID
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    coupon_code: str | None = Field(default=None, max_length=40)


class CounterPaymentCreate(BaseModel):
    method: str = Field(pattern="^(CASH|CARD_POS|UPI_COUNTER)$")
    amount: Decimal = Field(gt=0)
    idempotency_key: str = Field(min_length=8, max_length=128)


class RazorpayVerifyRequest(BaseModel):
    invoice_id: uuid.UUID
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class RefundCreate(BaseModel):
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3, max_length=300)


def _serialize_invoice(inv: Invoice) -> dict:
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "table_session_id": inv.table_session_id,
        "branch_id": inv.branch_id,
        "subtotal_amount": float(inv.subtotal_amount),
        "discount_amount": float(inv.discount_amount),
        "cgst_amount": float(inv.cgst_amount),
        "sgst_amount": float(inv.sgst_amount),
        "total_amount": float(inv.total_amount),
        "paid_amount": float(inv.paid_amount),
        "balance_due": float((inv.total_amount - inv.paid_amount).quantize(Decimal("0.01"))),
        "payment_status": inv.payment_status,
        "line_items": inv.line_items_json,
        "created_at": inv.created_at,
    }


async def _apply_captured_payment(db: AsyncSession, inv: Invoice, amount: Decimal) -> None:
    inv.paid_amount = (Decimal(inv.paid_amount) + amount).quantize(Decimal("0.01"))
    if inv.paid_amount >= Decimal(inv.total_amount):
        inv.payment_status = "PAID"
        session = (await db.execute(select(TableSession).where(TableSession.id == inv.table_session_id))).scalar_one_or_none()
        if session:
            session.status = "CLOSED"
            session.closed_at = datetime.now(UTC)
            table = (await db.execute(select(DiningTable).where(DiningTable.id == session.table_id))).scalar_one_or_none()
            if table:
                table.status = "AVAILABLE"
    else:
        inv.payment_status = "PARTIALLY_PAID"


@router.get("/open-sessions")
async def list_open_sessions(
    ctx: TenantContext = Depends(require_permissions("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    sessions = (
        await db.execute(
            select(TableSession, DiningTable)
            .join(DiningTable, TableSession.table_id == DiningTable.id)
            .where(
                TableSession.restaurant_id == ctx.restaurant_id,
                TableSession.status.notin_(["CLOSED"]),
            )
            .order_by(TableSession.opened_at.asc())
        )
    ).all()

    result = []
    for s, tbl in sessions:
        orders = (
            await db.execute(
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.table_session_id == s.id, Order.status != "CANCELLED")
            )
        ).scalars().all()
        inv = (
            await db.execute(select(Invoice).where(Invoice.table_session_id == s.id))
        ).scalar_one_or_none()
        subtotal = sum((Decimal(o.subtotal_amount) for o in orders), Decimal("0.00"))
        result.append(
            {
                "session_id": s.id,
                "table_number": tbl.table_number,
                "status": s.status,
                "order_count": len(orders),
                "subtotal_amount": float(subtotal),
                "invoice": _serialize_invoice(inv) if inv else None,
            }
        )
    return result


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
async def generate_invoice(
    payload: InvoiceCreate,
    ctx: TenantContext = Depends(require_permissions("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.id == payload.table_session_id,
                TableSession.restaurant_id == ctx.restaurant_id,
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table session not found")

    existing = (
        await db.execute(select(Invoice).where(Invoice.table_session_id == session.id))
    ).scalar_one_or_none()
    if existing:
        return _serialize_invoice(existing)

    orders = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.table_session_id == session.id, Order.status != "CANCELLED")
        )
    ).scalars().all()
    if not orders:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No billable orders in session")

    subtotal = sum((Decimal(o.subtotal_amount) for o in orders), Decimal("0.00")).quantize(Decimal("0.01"))
    coupon_discount = Decimal("0.00")
    if payload.coupon_code:
        coupon = (
            await db.execute(
                select(Coupon).where(
                    Coupon.restaurant_id == ctx.restaurant_id,
                    Coupon.code == payload.coupon_code.strip().upper(),
                    Coupon.is_active.is_(True),
                    Coupon.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if not coupon:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or inactive coupon code")
        if subtotal < Decimal(coupon.min_order_amount):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order does not meet coupon minimum")
        if coupon.discount_type == "PERCENT":
            coupon_discount = (subtotal * Decimal(coupon.discount_value) / Decimal("100")).quantize(Decimal("0.01"))
        else:
            coupon_discount = Decimal(coupon.discount_value).quantize(Decimal("0.01"))

    discount = min(payload.discount_amount + coupon_discount, subtotal).quantize(Decimal("0.01"))
    taxable = subtotal - discount
    cgst = (taxable * HALF_GST_RATE).quantize(Decimal("0.01"))
    sgst = (taxable * HALF_GST_RATE).quantize(Decimal("0.01"))
    total = (taxable + cgst + sgst).quantize(Decimal("0.01"))

    line_items = [
        {
            "order_number": o.order_number,
            "item_name": it.item_name,
            "quantity": it.quantity,
            "unit_price": float(it.unit_price),
            "line_total": float(it.line_total),
        }
        for o in orders
        for it in o.items
    ]

    inv = Invoice(
        restaurant_id=ctx.restaurant_id,
        branch_id=session.branch_id,
        table_session_id=session.id,
        invoice_number=f"INV-{uuid.uuid4().hex[:8].upper()}",
        subtotal_amount=subtotal,
        discount_amount=discount,
        cgst_amount=cgst,
        sgst_amount=sgst,
        total_amount=total,
        line_items_json=line_items,
    )
    db.add(inv)
    await db.flush()
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="INVOICE_GENERATED",
        resource_type="invoice",
        resource_id=str(inv.id),
        metadata={"total": str(total)},
    )
    await db.commit()
    return _serialize_invoice(inv)


@router.post("/invoices/{invoice_id}/payments", status_code=status.HTTP_201_CREATED)
async def record_counter_payment(
    invoice_id: uuid.UUID,
    payload: CounterPaymentCreate,
    ctx: TenantContext = Depends(require_permissions("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.restaurant_id == ctx.restaurant_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    existing = (
        await db.execute(
            select(Payment).where(
                Payment.restaurant_id == ctx.restaurant_id,
                Payment.idempotency_key == payload.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return {"payment_id": existing.id, "status": existing.status, "invoice_status": inv.payment_status}

    balance = (Decimal(inv.total_amount) - Decimal(inv.paid_amount)).quantize(Decimal("0.01"))
    if balance <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is already fully paid")

    amt = min(payload.amount, balance).quantize(Decimal("0.01"))
    pay = Payment(
        restaurant_id=ctx.restaurant_id,
        branch_id=inv.branch_id,
        invoice_id=inv.id,
        method=payload.method,
        amount=amt,
        status="CAPTURED",
        idempotency_key=payload.idempotency_key,
        recorded_by_user_id=ctx.user_id,
    )
    db.add(pay)
    await db.flush()
    db.add(
        TableSessionPayment(
            restaurant_id=ctx.restaurant_id,
            table_session_id=inv.table_session_id,
            payment_id=pay.id,
        )
    )
    await _apply_captured_payment(db, inv, amt)
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="PAYMENT_RECORDED",
        resource_type="payment",
        resource_id=str(pay.id),
        metadata={"method": payload.method, "amount": str(amt)},
    )
    await db.commit()
    await hub.broadcast(
        ctx.restaurant_id,
        inv.branch_id,
        "payment.updated",
        {"invoice_id": str(inv.id), "payment_status": inv.payment_status},
    )
    return {
        "payment_id": pay.id,
        "status": pay.status,
        "amount": float(pay.amount),
        "invoice_status": inv.payment_status,
        "balance_due": float((Decimal(inv.total_amount) - Decimal(inv.paid_amount)).quantize(Decimal("0.01"))),
    }


@router.post("/invoices/{invoice_id}/razorpay-order")
async def create_rzp_order(
    invoice_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.restaurant_id == ctx.restaurant_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    balance = (Decimal(inv.total_amount) - Decimal(inv.paid_amount)).quantize(Decimal("0.01"))
    if balance <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice already paid")

    try:
        rzp_order = await create_razorpay_order(amount_inr=balance, receipt=inv.invoice_number)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    pay = Payment(
        restaurant_id=ctx.restaurant_id,
        branch_id=inv.branch_id,
        invoice_id=inv.id,
        method="RAZORPAY",
        amount=balance,
        status="PENDING",
        idempotency_key=f"rzp_{rzp_order['id']}",
        razorpay_order_id=rzp_order["id"],
        recorded_by_user_id=ctx.user_id,
    )
    db.add(pay)
    await db.commit()
    return {"razorpay_order_id": rzp_order["id"], "amount_paise": rzp_order["amount"], "currency": "INR"}


@router.post("/razorpay/verify")
async def verify_rzp_payment(
    payload: RazorpayVerifyRequest,
    ctx: TenantContext = Depends(require_permissions("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    if not verify_razorpay_payment_signature(
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature")

    pay = (
        await db.execute(
            select(Payment).where(
                Payment.razorpay_order_id == payload.razorpay_order_id,
                Payment.restaurant_id == ctx.restaurant_id,
                Payment.invoice_id == payload.invoice_id,
            )
        )
    ).scalar_one_or_none()
    if not pay:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending Razorpay payment not found")

    inv = (await db.execute(select(Invoice).where(Invoice.id == pay.invoice_id))).scalar_one()
    if pay.status == "CAPTURED":
        return {"status": "CAPTURED", "invoice_status": inv.payment_status}

    pay.status = "CAPTURED"
    pay.razorpay_payment_id = payload.razorpay_payment_id
    await _apply_captured_payment(db, inv, Decimal(pay.amount))
    await db.commit()
    return {"status": "CAPTURED", "invoice_status": inv.payment_status}


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_razorpay_webhook_signature(raw_body=raw_body, webhook_signature=x_razorpay_signature):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook signature")

    event = json.loads(raw_body.decode("utf-8"))
    if event.get("event") == "payment.captured":
        entity = event["payload"]["payment"]["entity"]
        rzp_order_id = entity.get("order_id")
        rzp_payment_id = entity.get("id")
        pay = (
            await db.execute(select(Payment).where(Payment.razorpay_order_id == rzp_order_id))
        ).scalar_one_or_none()
        if pay and pay.status != "CAPTURED":
            inv = (await db.execute(select(Invoice).where(Invoice.id == pay.invoice_id))).scalar_one()
            pay.status = "CAPTURED"
            pay.razorpay_payment_id = rzp_payment_id
            await _apply_captured_payment(db, inv, Decimal(pay.amount))
            await db.commit()
    return {"received": True}


@router.post("/payments/{payment_id}/refund", status_code=status.HTTP_201_CREATED)
async def refund_payment(
    payment_id: uuid.UUID,
    payload: RefundCreate,
    ctx: TenantContext = Depends(require_permissions("billing:refund")),
    db: AsyncSession = Depends(get_db),
):
    pay = (
        await db.execute(
            select(Payment).where(Payment.id == payment_id, Payment.restaurant_id == ctx.restaurant_id)
        )
    ).scalar_one_or_none()
    if not pay or pay.status != "CAPTURED":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Captured payment not found")

    prior_refunds = (
        await db.execute(select(Refund).where(Refund.payment_id == pay.id))
    ).scalars().all()
    refunded_so_far = sum((Decimal(r.amount) for r in prior_refunds), Decimal("0.00"))
    if refunded_so_far + payload.amount > Decimal(pay.amount):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refund exceeds captured payment amount")

    refund = Refund(
        restaurant_id=ctx.restaurant_id,
        payment_id=pay.id,
        amount=payload.amount.quantize(Decimal("0.01")),
        reason=payload.reason.strip(),
        processed_by_user_id=ctx.user_id,
    )
    db.add(refund)

    inv = (await db.execute(select(Invoice).where(Invoice.id == pay.invoice_id))).scalar_one()
    if refunded_so_far + payload.amount >= Decimal(inv.paid_amount):
        inv.payment_status = "REFUNDED"

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="PAYMENT_REFUNDED",
        resource_type="refund",
        resource_id=str(refund.id),
        metadata={"payment_id": str(pay.id), "amount": str(refund.amount)},
    )
    await db.commit()
    return {"refund_id": refund.id, "status": refund.status, "invoice_status": inv.payment_status}


@router.get("/closing-report")
async def daily_closing_report(
    ctx: TenantContext = Depends(require_permissions("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    payments = (
        await db.execute(
            select(Payment).where(Payment.restaurant_id == ctx.restaurant_id, Payment.status == "CAPTURED")
        )
    ).scalars().all()
    refunds = (
        await db.execute(select(Refund).where(Refund.restaurant_id == ctx.restaurant_id))
    ).scalars().all()

    by_method: dict[str, Decimal] = {}
    for p in payments:
        by_method[p.method] = by_method.get(p.method, Decimal("0.00")) + Decimal(p.amount)

    total_collected = sum(by_method.values(), Decimal("0.00"))
    total_refunded = sum((Decimal(r.amount) for r in refunds), Decimal("0.00"))

    return {
        "total_collected": float(total_collected),
        "total_refunded": float(total_refunded),
        "net_revenue": float(total_collected - total_refunded),
        "by_method": {k: float(v) for k, v in by_method.items()},
        "payment_count": len(payments),
    }
