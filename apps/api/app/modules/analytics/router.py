import csv
from datetime import UTC, datetime, timedelta
import io
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.billing import Invoice, Payment
from app.models.foundation import Role, Staff, User
from app.models.ordering import DiningTable, Order, OrderItem
from app.models.platform import Review

router = APIRouter(prefix="/analytics", tags=["Owner Analytics & Reports"])


@router.get("/overview")
async def get_owner_overview(
    period: str = Query(default="all", pattern="^(today|7d|30d|all)$"),
    ctx: TenantContext = Depends(require_permissions("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(UTC)
    cutoff = None
    if period == "today":
        cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "7d":
        cutoff = now - timedelta(days=7)
    elif period == "30d":
        cutoff = now - timedelta(days=30)

    order_stmt = select(Order).where(Order.restaurant_id == ctx.restaurant_id, Order.deleted_at.is_(None))
    if cutoff:
        order_stmt = order_stmt.where(Order.created_at >= cutoff)
    orders = (await db.execute(order_stmt)).scalars().all()

    active_orders = [o for o in orders if o.status != "CANCELLED"]
    total_sales = sum((Decimal(o.total_amount) for o in active_orders), Decimal("0.00"))
    total_orders = len(active_orders)
    aov = (total_sales / total_orders).quantize(Decimal("0.01")) if total_orders > 0 else Decimal("0.00")
    pending_orders = sum(1 for o in active_orders if o.status in {"PENDING", "ACCEPTED", "PREPARING", "READY"})
    completed_orders = sum(1 for o in active_orders if o.status == "SERVED")

    tables = (
        await db.execute(
            select(DiningTable).where(DiningTable.restaurant_id == ctx.restaurant_id, DiningTable.deleted_at.is_(None))
        )
    ).scalars().all()
    active_tables = sum(1 for t in tables if t.status != "AVAILABLE")

    pay_stmt = select(Payment).where(Payment.restaurant_id == ctx.restaurant_id, Payment.status == "CAPTURED")
    if cutoff:
        pay_stmt = pay_stmt.where(Payment.created_at >= cutoff)
    payments = (await db.execute(pay_stmt)).scalars().all()
    payment_summary: dict[str, float] = {}
    total_collected = Decimal("0.00")
    for p in payments:
        payment_summary[p.method] = round(payment_summary.get(p.method, 0.0) + float(p.amount), 2)
        total_collected += Decimal(p.amount)

    inv_stmt = (
        select(Invoice)
        .where(Invoice.restaurant_id == ctx.restaurant_id, Invoice.payment_status == "PAID")
        .order_by(Invoice.created_at.desc())
        .limit(15)
    )
    if cutoff:
        inv_stmt = inv_stmt.where(Invoice.created_at >= cutoff)
    paid_invoices = (await db.execute(inv_stmt)).scalars().all()

    bill_count_stmt = select(func.count(Invoice.id)).where(
        Invoice.restaurant_id == ctx.restaurant_id,
        Invoice.payment_status == "PAID",
    )
    if cutoff:
        bill_count_stmt = bill_count_stmt.where(Invoice.created_at >= cutoff)
    total_bills = (await db.execute(bill_count_stmt)).scalar_one()

    popular_rows = (
        await db.execute(
            select(OrderItem.item_name, func.sum(OrderItem.quantity).label("qty"))
            .where(OrderItem.restaurant_id == ctx.restaurant_id)
            .group_by(OrderItem.item_name)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(5)
        )
    ).all()

    reviews = (
        await db.execute(
            select(Review)
            .where(Review.restaurant_id == ctx.restaurant_id)
            .order_by(Review.created_at.desc())
            .limit(10)
        )
    ).scalars().all()

    waiter_rows = (
        await db.execute(
            select(User.id, User.full_name)
            .join(Staff, Staff.user_id == User.id)
            .join(Role, Staff.role_id == Role.id)
            .where(
                Staff.restaurant_id == ctx.restaurant_id,
                Staff.deleted_at.is_(None),
                Role.name == "WAITER",
            )
        )
    ).all()
    waiter_performance = []
    for wid, wname in waiter_rows:
        served_orders = [o for o in active_orders if o.waiter_id == wid and o.status == "SERVED"]
        tables_served = len({o.table_session_id for o in served_orders})
        amount_made = sum((Decimal(o.total_amount) for o in served_orders), Decimal("0.00"))
        waiter_performance.append(
            {
                "waiter_id": wid,
                "waiter_name": wname,
                "tables_served": tables_served,
                "orders_served": len(served_orders),
                "total_amount_made": float(amount_made),
            }
        )

    return {
        "total_sales": float(total_sales),
        "total_orders": total_orders,
        "average_order_value": float(aov),
        "active_tables": active_tables,
        "total_tables": len(tables),
        "pending_orders": pending_orders,
        "completed_orders": completed_orders,
        "total_collected": float(total_collected.quantize(Decimal("0.01"))),
        "total_bills": int(total_bills),
        "payment_summary": payment_summary,
        "recent_bills": [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "subtotal_amount": float(inv.subtotal_amount),
                "cgst_amount": float(inv.cgst_amount),
                "sgst_amount": float(inv.sgst_amount),
                "total_amount": float(inv.total_amount),
                "created_at": inv.created_at,
            }
            for inv in paid_invoices
        ],
        "popular_dishes": [{"item_name": r[0], "quantity": int(r[1])} for r in popular_rows],
        "waiter_performance": waiter_performance,
        "reviews": [
            {"id": rv.id, "rating": rv.rating, "comment": rv.comment, "created_at": rv.created_at}
            for rv in reviews
        ],
    }


@router.get("/export/orders.csv")
async def export_orders_csv(
    ctx: TenantContext = Depends(require_permissions("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    orders = (
        await db.execute(
            select(Order)
            .where(Order.restaurant_id == ctx.restaurant_id, Order.deleted_at.is_(None))
            .order_by(Order.created_at.desc())
        )
    ).scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Order Number", "Status", "Subtotal", "Tax", "Total", "Created At"])
    for o in orders:
        writer.writerow([o.order_number, o.status, f"{o.subtotal_amount:.2f}", f"{o.tax_amount:.2f}", f"{o.total_amount:.2f}", o.created_at.isoformat()])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=dineos-orders-report.csv"},
    )
