import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.billing import Invoice, PaymentRecord
from app.models.enums import UserRole
from app.models.finance import ExpenseEntry
from app.models.purchases import PurchaseOrder
from app.modules.finance.schemas import ExpenseCreateRequest, FinancialSummaryResponse


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ensure_finance_summary_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Financial profit reports are restricted to Restaurant Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _ensure_expense_entry_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Expense entry is restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def record_expense(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ExpenseCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> ExpenseEntry:
    _ensure_expense_entry_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    entry = ExpenseEntry(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        category=payload.category,
        title=payload.title.strip(),
        amount=_money(Decimal(payload.amount)),
        expense_date=payload.expense_date,
        payment_method=payload.payment_method,
        reference=payload.reference.strip() if payload.reference else None,
        notes=payload.notes.strip() if payload.notes else None,
        recorded_by_user_id=actor.user.id,
    )
    db.add(entry)
    db.flush()
    record_audit_log(
        db,
        action="finance.expense_recorded",
        resource_type="expense",
        resource_id=entry.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"category": entry.category, "amount": str(entry.amount)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(entry)
    return entry


def list_expenses(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[ExpenseEntry]:
    _ensure_expense_entry_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    query = select(ExpenseEntry).where(
        ExpenseEntry.restaurant_id == restaurant_id,
        ExpenseEntry.branch_id == branch_id,
    )
    if start_date is not None:
        query = query.where(ExpenseEntry.expense_date >= start_date)
    if end_date is not None:
        query = query.where(ExpenseEntry.expense_date <= end_date)
    return list(db.scalars(query.order_by(ExpenseEntry.expense_date.desc())).all())


def get_financial_summary(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> FinancialSummaryResponse:
    """Distinguish revenue, discounts, taxes, refunds, purchases, expenses & estimated profit."""
    _ensure_finance_summary_role(actor)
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
    pos = list(
        db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == restaurant_id,
                PurchaseOrder.branch_id == branch_id,
                PurchaseOrder.status == "RECEIVED",
            )
        ).all()
    )
    expenses = list(
        db.scalars(
            select(ExpenseEntry).where(
                ExpenseEntry.restaurant_id == restaurant_id,
                ExpenseEntry.branch_id == branch_id,
            )
        ).all()
    )

    gross_revenue = _money(sum((Decimal(i.subtotal_amount) for i in invoices), Decimal("0.00")))
    discounts = _money(sum((Decimal(i.discount_amount) for i in invoices), Decimal("0.00")))
    refunds = _money(sum((Decimal(i.refunded_amount) for i in invoices), Decimal("0.00")))
    tax_cgst = _money(sum((Decimal(i.cgst_amount) for i in invoices), Decimal("0.00")))
    tax_sgst = _money(sum((Decimal(i.sgst_amount) for i in invoices), Decimal("0.00")))
    tax_total = _money(tax_cgst + tax_sgst)
    net_revenue = _money(gross_revenue - discounts - refunds)

    purchase_spend = _money(sum((Decimal(p.total_amount) for p in pos), Decimal("0.00")))
    operating_expenses = _money(sum((Decimal(e.amount) for e in expenses), Decimal("0.00")))

    by_category: dict[str, Decimal] = {}
    for e in expenses:
        by_category[e.category] = _money(
            by_category.get(e.category, Decimal("0.00")) + Decimal(e.amount)
        )

    payment_breakdown: dict[str, Decimal] = {}
    for p in payments:
        payment_breakdown[p.method] = _money(
            payment_breakdown.get(p.method, Decimal("0.00")) + Decimal(p.amount)
        )

    estimated_gross_profit = _money(net_revenue - purchase_spend)
    estimated_net_profit = _money(estimated_gross_profit - operating_expenses)

    return FinancialSummaryResponse(
        gross_revenue=gross_revenue,
        discounts_total=discounts,
        refunds_total=refunds,
        net_revenue=net_revenue,
        tax_cgst=tax_cgst,
        tax_sgst=tax_sgst,
        tax_total=tax_total,
        purchase_spend=purchase_spend,
        operating_expenses=operating_expenses,
        expenses_by_category=by_category,
        estimated_gross_profit=estimated_gross_profit,
        estimated_net_profit=estimated_net_profit,
        payment_breakdown=payment_breakdown,
    )
