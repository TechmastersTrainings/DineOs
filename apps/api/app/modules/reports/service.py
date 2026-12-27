import csv
import io
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.models.billing import Invoice
from app.models.crm import CustomerProfile
from app.models.enums import OrderStatus, TableStatus, UserRole
from app.models.menu import CustomerOrder
from app.models.tables import DiningTable
from app.models.tenant import Branch
from app.modules.reports.schemas import (
    BranchComparisonMetric,
    PeakHourMetric,
    SalesReportResponse,
    TopItemMetric,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _safe_csv_cell(value: object) -> str:
    """Neutralize CSV formula injection (leading =, +, -, @, tab, CR)."""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _ensure_owner_or_admin(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Sales and business analytics reports are restricted to Restaurant Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def build_sales_report(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
    branch_id: uuid.UUID | None = None,
) -> SalesReportResponse:
    _ensure_owner_or_admin(actor)
    assert_restaurant_access(actor, restaurant_id)

    orders_q = (
        select(CustomerOrder)
        .where(CustomerOrder.restaurant_id == restaurant_id)
        .options(selectinload(CustomerOrder.items))
    )
    inv_q = select(Invoice).where(Invoice.restaurant_id == restaurant_id)
    tbl_q = select(DiningTable).where(
        DiningTable.restaurant_id == restaurant_id,
        DiningTable.is_active.is_(True),
    )
    if branch_id is not None:
        orders_q = orders_q.where(CustomerOrder.branch_id == branch_id)
        inv_q = inv_q.where(Invoice.branch_id == branch_id)
        tbl_q = tbl_q.where(DiningTable.branch_id == branch_id)

    orders = list(db.scalars(orders_q).all())
    invoices = list(db.scalars(inv_q).all())
    tables = list(db.scalars(tbl_q).all())
    branches = list(db.scalars(select(Branch).where(Branch.restaurant_id == restaurant_id)).all())
    customers = list(
        db.scalars(
            select(CustomerProfile).where(CustomerProfile.restaurant_id == restaurant_id)
        ).all()
    )

    completed_orders = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)
    cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)

    gross_rev = _money(sum((Decimal(i.subtotal_amount) for i in invoices), Decimal("0.00")))
    discounts = _money(sum((Decimal(i.discount_amount) for i in invoices), Decimal("0.00")))
    refunds = _money(sum((Decimal(i.refunded_amount) for i in invoices), Decimal("0.00")))
    net_rev = _money(gross_rev - discounts - refunds)

    active_orders = [o for o in orders if o.status != OrderStatus.CANCELLED]
    aov = (
        _money(
            sum((Decimal(o.total_amount) for o in active_orders), Decimal("0.00"))
            / Decimal(len(active_orders))
        )
        if active_orders
        else Decimal("0.00")
    )

    occupied = sum(
        1
        for t in tables
        if t.status
        in {TableStatus.OCCUPIED, TableStatus.BILL_REQUESTED, TableStatus.PAYMENT_PENDING}
    )
    occupancy_pct = round((occupied / len(tables)) * 100.0, 1) if tables else 0.0

    item_qty: dict[str, int] = {}
    item_rev: dict[str, Decimal] = {}
    hour_counts: dict[int, int] = {}
    branch_orders: dict[uuid.UUID, int] = {}
    branch_rev: dict[uuid.UUID, Decimal] = {}

    for o in active_orders:
        ts = o.created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        hour_counts[ts.hour] = hour_counts.get(ts.hour, 0) + 1
        branch_orders[o.branch_id] = branch_orders.get(o.branch_id, 0) + 1
        branch_rev[o.branch_id] = _money(
            branch_rev.get(o.branch_id, Decimal("0.00")) + Decimal(o.total_amount)
        )
        for line in o.items:
            name = line.item_name_snapshot
            item_qty[name] = item_qty.get(name, 0) + line.quantity
            item_rev[name] = _money(item_rev.get(name, Decimal("0.00")) + Decimal(line.line_total))

    item_metrics = [
        TopItemMetric(item_name=name, quantity_sold=qty, revenue=item_rev[name])
        for name, qty in item_qty.items()
    ]
    best_selling = sorted(item_metrics, key=lambda x: (-x.quantity_sold, x.item_name))[:5]
    slow_moving = sorted(item_metrics, key=lambda x: (x.quantity_sold, x.item_name))[:5]

    peak_hours = [
        PeakHourMetric(hour=h, orders_count=c)
        for h, c in sorted(hour_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    ]

    branch_comparison = [
        BranchComparisonMetric(
            branch_id=b.id,
            branch_name=b.name,
            branch_code=b.code,
            orders_count=branch_orders.get(b.id, 0),
            revenue=branch_rev.get(b.id, Decimal("0.00")),
        )
        for b in branches
    ]

    repeat_customers = sum(1 for c in customers if c.visit_count >= 2)

    return SalesReportResponse(
        total_orders=len(orders),
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        gross_revenue=gross_rev,
        net_revenue=net_rev,
        average_order_value=aov,
        table_occupancy_percent=occupancy_pct,
        total_customers=len(customers),
        repeat_customers=repeat_customers,
        best_selling_items=best_selling,
        slow_moving_items=slow_moving,
        peak_hours=peak_hours,
        branch_comparison=branch_comparison,
    )


def export_sales_report_csv(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
    branch_id: uuid.UUID | None = None,
) -> str:
    report = build_sales_report(db, restaurant_id=restaurant_id, actor=actor, branch_id=branch_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Name", "Metric", "Value", f"Generated {datetime.now(UTC).date()}"])
    writer.writerow(["Summary", "Total Orders", "count", report.total_orders, ""])
    writer.writerow(["Summary", "Net Revenue", "amount", report.net_revenue, ""])
    writer.writerow(["Summary", "Average Order Value", "amount", report.average_order_value, ""])
    writer.writerow(["Summary", "Occupancy %", "percent", report.table_occupancy_percent, ""])
    for item in report.best_selling_items:
        writer.writerow(
            [
                "Best Seller",
                _safe_csv_cell(item.item_name),
                "qty",
                item.quantity_sold,
                item.revenue,
            ]
        )
    for branch in report.branch_comparison:
        writer.writerow(
            [
                "Branch",
                _safe_csv_cell(branch.branch_name),
                "orders",
                branch.orders_count,
                branch.revenue,
            ]
        )
    return buf.getvalue()
