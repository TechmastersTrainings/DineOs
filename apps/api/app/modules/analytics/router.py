import csv
from datetime import UTC, datetime, timedelta
import io
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, select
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

    order_agg_stmt = select(
        func.count(Order.id),
        func.coalesce(func.sum(Order.total_amount), 0),
        func.count(case((Order.status.in_(["PENDING", "ACCEPTED", "PREPARING", "READY"]), 1))),
        func.count(case((Order.status == "SERVED", 1))),
    ).where(
        Order.restaurant_id == ctx.restaurant_id,
        Order.deleted_at.is_(None),
        Order.status != "CANCELLED",
    )
    if cutoff:
        order_agg_stmt = order_agg_stmt.where(Order.created_at >= cutoff)
    total_orders, total_sales_raw, pending_orders, completed_orders = (await db.execute(order_agg_stmt)).one()
    total_orders = int(total_orders or 0)
    total_sales = Decimal(total_sales_raw or 0).quantize(Decimal("0.01"))
    aov = (total_sales / total_orders).quantize(Decimal("0.01")) if total_orders > 0 else Decimal("0.00")
    pending_orders = int(pending_orders or 0)
    completed_orders = int(completed_orders or 0)

    total_tables, active_tables = (
        await db.execute(
            select(
                func.count(DiningTable.id),
                func.count(case((DiningTable.status != "AVAILABLE", 1))),
            ).where(DiningTable.restaurant_id == ctx.restaurant_id, DiningTable.deleted_at.is_(None))
        )
    ).one()
    total_tables = int(total_tables or 0)
    active_tables = int(active_tables or 0)

    pay_agg_stmt = (
        select(Payment.method, func.coalesce(func.sum(Payment.amount), 0))
        .where(Payment.restaurant_id == ctx.restaurant_id, Payment.status == "CAPTURED")
        .group_by(Payment.method)
    )
    if cutoff:
        pay_agg_stmt = pay_agg_stmt.where(Payment.created_at >= cutoff)
    pay_rows = (await db.execute(pay_agg_stmt)).all()
    payment_summary: dict[str, float] = {}
    total_collected = Decimal("0.00")
    for method, amt in pay_rows:
        dec_amt = Decimal(amt or 0)
        payment_summary[method] = round(float(dec_amt), 2)
        total_collected += dec_amt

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
    waiter_stats_stmt = (
        select(
            Order.waiter_id,
            func.count(func.distinct(Order.table_session_id)),
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), 0),
        )
        .where(
            Order.restaurant_id == ctx.restaurant_id,
            Order.deleted_at.is_(None),
            Order.status == "SERVED",
            Order.waiter_id.is_not(None),
        )
        .group_by(Order.waiter_id)
    )
    if cutoff:
        waiter_stats_stmt = waiter_stats_stmt.where(Order.created_at >= cutoff)
    waiter_stats_map = {
        wid: (int(ts or 0), int(os_cnt or 0), float(Decimal(amt or 0).quantize(Decimal("0.01"))))
        for wid, ts, os_cnt, amt in (await db.execute(waiter_stats_stmt)).all()
    }

    waiter_performance = []
    for wid, wname in waiter_rows:
        ts_cnt, os_cnt, amt_made = waiter_stats_map.get(wid, (0, 0, 0.0))
        waiter_performance.append(
            {
                "waiter_id": wid,
                "waiter_name": wname,
                "tables_served": ts_cnt,
                "orders_served": os_cnt,
                "total_amount_made": amt_made,
            }
        )

    return {
        "total_sales": float(total_sales),
        "total_orders": total_orders,
        "average_order_value": float(aov),
        "active_tables": active_tables,
        "total_tables": total_tables,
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
