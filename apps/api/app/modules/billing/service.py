import secrets
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.billing import CashClosing, Invoice, PaymentRecord, RefundRecord
from app.models.enums import OrderStatus, TableStatus, UserRole
from app.models.menu import CustomerOrder, OrderStatusHistory
from app.models.tables import DiningTable
from app.models.tenant import Restaurant
from app.modules.billing.schemas import (
    CashClosingRequest,
    InvoiceGenerateRequest,
    PaymentCreateRequest,
    ReconciliationSummaryResponse,
    RefundCreateRequest,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ensure_billing_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Billing, discounts, and refunds are restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _load_invoice(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
) -> Invoice:
    inv = db.scalar(
        select(Invoice)
        .where(
            Invoice.id == invoice_id,
            Invoice.restaurant_id == restaurant_id,
            Invoice.branch_id == branch_id,
        )
        .options(selectinload(Invoice.payments), selectinload(Invoice.refunds))
    )
    if inv is None:
        raise AppError(message="Invoice not found.", status_code=404, code="INVOICE_NOT_FOUND")
    return inv


def generate_invoice(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: InvoiceGenerateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Invoice:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)

    order = db.scalar(
        select(CustomerOrder)
        .where(
            CustomerOrder.id == payload.order_id,
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
        )
        .options(selectinload(CustomerOrder.items))
    )
    if order is None:
        raise AppError(message="Order not found.", status_code=404, code="ORDER_NOT_FOUND")
    if order.status == OrderStatus.CANCELLED:
        raise AppError(
            message="Cannot generate an invoice for a cancelled order.",
            status_code=409,
            code="ORDER_CANCELLED",
        )

    existing = db.scalar(
        select(Invoice)
        .where(Invoice.order_id == order.id)
        .options(selectinload(Invoice.payments), selectinload(Invoice.refunds))
    )
    if existing is not None:
        return existing

    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    subtotal = _money(Decimal(order.subtotal_amount))
    discount = _money(Decimal(payload.discount_amount))
    if discount > subtotal:
        raise AppError(
            message="Discount cannot exceed order subtotal.",
            status_code=400,
            code="INVALID_DISCOUNT",
        )

    taxable_base = _money(subtotal - discount)
    service_charge = (
        _money(taxable_base * Decimal(restaurant.service_charge_percent) / Decimal(100))
        if restaurant.service_charge_enabled
        else Decimal("0.00")
    )
    tax_base = (
        _money(taxable_base + service_charge) if restaurant.service_charge_taxable else taxable_base
    )
    if restaurant.prices_include_tax:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        total = _money(taxable_base + service_charge)
    else:
        cgst = _money(tax_base * Decimal(restaurant.cgst_percent) / Decimal(100))
        sgst = _money(tax_base * Decimal(restaurant.sgst_percent) / Decimal(100))
        total = _money(taxable_base + service_charge + cgst + sgst)

    inv_number = f"INV-{datetime.now(UTC).strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
    invoice = Invoice(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order.id,
        invoice_number=inv_number,
        order_type=payload.order_type,
        coupon_code=payload.coupon_code.strip().upper() if payload.coupon_code else None,
        subtotal_amount=subtotal,
        discount_amount=discount,
        service_charge_amount=service_charge,
        cgst_amount=cgst,
        sgst_amount=sgst,
        total_amount=total,
        paid_amount=Decimal("0.00"),
        refunded_amount=Decimal("0.00"),
        status="UNPAID",
        issued_by_user_id=actor.user.id,
    )
    db.add(invoice)
    if order.table_id is not None:
        table = db.get(DiningTable, order.table_id)
        if table is not None and table.status in {
            TableStatus.OCCUPIED,
            TableStatus.BILL_REQUESTED,
        }:
            table.status = TableStatus.PAYMENT_PENDING

    db.flush()
    record_audit_log(
        db,
        action="billing.invoice_generated",
        resource_type="invoice",
        resource_id=invoice.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"invoice_number": inv_number, "total": str(total)},
        ip_address=ip_address,
    )
    db.commit()
    return _load_invoice(
        db, restaurant_id=restaurant_id, branch_id=branch_id, invoice_id=invoice.id
    )


def list_invoices(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[Invoice]:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(Invoice)
            .where(Invoice.restaurant_id == restaurant_id, Invoice.branch_id == branch_id)
            .options(selectinload(Invoice.payments), selectinload(Invoice.refunds))
            .order_by(Invoice.created_at.desc())
        ).all()
    )


def record_payment(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
    payload: PaymentCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Invoice:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    invoice = _load_invoice(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        invoice_id=invoice_id,
    )

    ref = payload.transaction_ref.strip()
    dup = db.scalar(select(PaymentRecord.id).where(PaymentRecord.transaction_ref == ref))
    if dup is not None:
        raise AppError(
            message="Duplicate transaction reference. Payment was already recorded.",
            status_code=409,
            code="DUPLICATE_PAYMENT",
        )

    amount = _money(Decimal(payload.amount))
    remaining = _money(Decimal(invoice.total_amount) - Decimal(invoice.paid_amount))
    if amount > remaining:
        raise AppError(
            message=f"Payment exceeds remaining balance ({remaining}).",
            status_code=400,
            code="OVERPAYMENT",
        )

    payment = PaymentRecord(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        invoice_id=invoice.id,
        transaction_ref=ref,
        method=payload.method,
        provider=payload.provider,
        amount=amount,
        status="CONFIRMED",
        recorded_by_user_id=actor.user.id,
    )
    db.add(payment)
    invoice.paid_amount = _money(Decimal(invoice.paid_amount) + amount)

    if invoice.paid_amount >= invoice.total_amount:
        invoice.status = "PAID"
        order = db.get(CustomerOrder, invoice.order_id)
        if order is not None and order.status != OrderStatus.COMPLETED:
            old_st = order.status
            order.status = OrderStatus.COMPLETED
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=old_st.value,
                    to_status=OrderStatus.COMPLETED.value,
                    changed_by_user_id=actor.user.id,
                    reason=f"Paid in full ({invoice.invoice_number})",
                )
            )
            if order.table_id is not None:
                table = db.get(DiningTable, order.table_id)
                if table is not None:
                    table.status = TableStatus.CLEANING
    else:
        invoice.status = "PARTIALLY_PAID"

    record_audit_log(
        db,
        action="billing.payment_recorded",
        resource_type="invoice",
        resource_id=invoice.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"method": payload.method, "amount": str(amount), "ref": ref},
        ip_address=ip_address,
    )
    db.commit()
    return _load_invoice(
        db, restaurant_id=restaurant_id, branch_id=branch_id, invoice_id=invoice.id
    )


def record_refund(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
    payload: RefundCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Invoice:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    invoice = _load_invoice(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        invoice_id=invoice_id,
    )

    amount = _money(Decimal(payload.amount))
    refundable = _money(Decimal(invoice.paid_amount) - Decimal(invoice.refunded_amount))
    if amount > refundable:
        raise AppError(
            message=f"Refund exceeds refundable paid amount ({refundable}).",
            status_code=400,
            code="REFUND_EXCEEDS_PAID",
        )

    db.add(
        RefundRecord(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            invoice_id=invoice.id,
            payment_id=payload.payment_id,
            amount=amount,
            reason=payload.reason.strip(),
            approved_by_user_id=actor.user.id,
        )
    )
    invoice.refunded_amount = _money(Decimal(invoice.refunded_amount) + amount)
    if invoice.refunded_amount >= invoice.paid_amount and invoice.paid_amount > 0:
        invoice.status = "REFUNDED"

    record_audit_log(
        db,
        action="billing.refund_issued",
        resource_type="invoice",
        resource_id=invoice.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"amount": str(amount), "reason": payload.reason.strip()},
        ip_address=ip_address,
    )
    db.commit()
    return _load_invoice(
        db, restaurant_id=restaurant_id, branch_id=branch_id, invoice_id=invoice.id
    )


def get_reconciliation_summary(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> ReconciliationSummaryResponse:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    invoices = list(
        db.scalars(
            select(Invoice).where(
                Invoice.restaurant_id == restaurant_id,
                Invoice.branch_id == branch_id,
            )
        ).all()
    )
    payments = list(
        db.scalars(
            select(PaymentRecord).where(
                PaymentRecord.restaurant_id == restaurant_id,
                PaymentRecord.branch_id == branch_id,
                PaymentRecord.status == "CONFIRMED",
            )
        ).all()
    )
    by_method: dict[str, Decimal] = {}
    for p in payments:
        by_method[p.method] = _money(by_method.get(p.method, Decimal("0.00")) + Decimal(p.amount))

    return ReconciliationSummaryResponse(
        total_invoiced=_money(sum((Decimal(i.total_amount) for i in invoices), Decimal("0.00"))),
        total_collected=_money(sum((Decimal(i.paid_amount) for i in invoices), Decimal("0.00"))),
        total_refunded=_money(sum((Decimal(i.refunded_amount) for i in invoices), Decimal("0.00"))),
        by_method=by_method,
    )


def create_cash_closing(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: CashClosingRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CashClosing:
    _ensure_billing_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)

    cash_payments = list(
        db.scalars(
            select(PaymentRecord.amount).where(
                PaymentRecord.restaurant_id == restaurant_id,
                PaymentRecord.branch_id == branch_id,
                PaymentRecord.method == "CASH",
                PaymentRecord.status == "CONFIRMED",
            )
        ).all()
    )
    expected = _money(sum((Decimal(a) for a in cash_payments), Decimal("0.00")))
    actual = _money(Decimal(payload.actual_cash))
    discrepancy = _money(actual - expected)

    closing = CashClosing(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        expected_cash=expected,
        actual_cash=actual,
        discrepancy=discrepancy,
        notes=payload.notes.strip() if payload.notes else None,
        closed_by_user_id=actor.user.id,
    )
    db.add(closing)
    db.flush()
    record_audit_log(
        db,
        action="billing.cash_closing_recorded",
        resource_type="cash_closing",
        resource_id=closing.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"expected": str(expected), "actual": str(actual), "discrepancy": str(discrepancy)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(closing)
    return closing
