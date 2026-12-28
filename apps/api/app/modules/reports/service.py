import csv
import io
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.models.billing import Invoice, PaymentRecord
from app.models.crm import CustomerProfile
from app.models.enums import OrderStatus, TableStatus, UserRole
from app.models.inventory import Ingredient
from app.models.menu import CustomerOrder
from app.models.tables import DiningTable
from app.models.tenant import Branch, Restaurant
from app.modules.reports.schemas import (
    BranchComparisonMetric,
    EodSummaryResponse,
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


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def build_eod_summary(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
    branch_id: uuid.UUID | None = None,
) -> EodSummaryResponse:
    """Build today's End-of-Day owner digest with a ready-to-send WhatsApp message."""
    _ensure_owner_or_admin(actor)
    assert_restaurant_access(actor, restaurant_id)

    now = datetime.now(UTC)
    restaurant = db.get(Restaurant, restaurant_id)
    restaurant_name = restaurant.name if restaurant else "DineOS Restaurant"
    tz_name = (restaurant.timezone if restaurant and restaurant.timezone else None) or (
        "Asia/Kolkata"
    )
    try:
        local_tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        local_tz = ZoneInfo("Asia/Kolkata")
    local_now = now.astimezone(local_tz)
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)

    orders_q = (
        select(CustomerOrder)
        .where(
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.created_at >= day_start,
        )
        .options(selectinload(CustomerOrder.items))
    )
    inv_q = select(Invoice).where(
        Invoice.restaurant_id == restaurant_id,
        Invoice.created_at >= day_start,
    )
    pay_q = select(PaymentRecord).where(
        PaymentRecord.restaurant_id == restaurant_id,
        PaymentRecord.created_at >= day_start,
        PaymentRecord.status == "CONFIRMED",
    )
    ing_q = select(Ingredient).where(Ingredient.restaurant_id == restaurant_id)
    if branch_id is not None:
        orders_q = orders_q.where(CustomerOrder.branch_id == branch_id)
        inv_q = inv_q.where(Invoice.branch_id == branch_id)
        pay_q = pay_q.where(PaymentRecord.branch_id == branch_id)
        ing_q = ing_q.where(Ingredient.branch_id == branch_id)

    orders = list(db.scalars(orders_q).all())
    invoices = list(db.scalars(inv_q).all())
    payments = list(db.scalars(pay_q).all())
    ingredients = list(db.scalars(ing_q).all())

    completed_orders = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)
    cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)

    gross_rev = _money(sum((Decimal(i.subtotal_amount) for i in invoices), Decimal("0.00")))
    discounts = _money(sum((Decimal(i.discount_amount) for i in invoices), Decimal("0.00")))
    refunds = _money(sum((Decimal(i.refunded_amount) for i in invoices), Decimal("0.00")))
    net_rev = _money(gross_rev - discounts - refunds)

    cash_total = _money(
        sum((Decimal(p.amount) for p in payments if p.method.upper() == "CASH"), Decimal("0.00"))
    )
    upi_total = _money(
        sum((Decimal(p.amount) for p in payments if p.method.upper() == "UPI"), Decimal("0.00"))
    )
    card_total = _money(
        sum((Decimal(p.amount) for p in payments if p.method.upper() == "CARD"), Decimal("0.00"))
    )

    low_stock_count = sum(
        1 for ing in ingredients if Decimal(ing.current_stock) <= Decimal(ing.min_stock_level)
    )

    active_kds_q = select(CustomerOrder).where(
        CustomerOrder.restaurant_id == restaurant_id,
        CustomerOrder.status.in_(
            (OrderStatus.PENDING, OrderStatus.ACCEPTED, OrderStatus.PREPARING)
        ),
    )
    if branch_id is not None:
        active_kds_q = active_kds_q.where(CustomerOrder.branch_id == branch_id)
    delayed_kds_count = 0
    for order in db.scalars(active_kds_q).all():
        if order.source == "QR" and order.status == OrderStatus.PENDING:
            continue
        ref = _as_utc(order.prep_started_at) or _as_utc(order.created_at) or now
        if (now - ref).total_seconds() / 60.0 >= 15:
            delayed_kds_count += 1

    item_totals: dict[str, tuple[int, Decimal]] = {}
    for order in orders:
        if order.status == OrderStatus.CANCELLED:
            continue
        for line in order.items:
            qty, rev = item_totals.get(line.item_name_snapshot, (0, Decimal("0.00")))
            item_totals[line.item_name_snapshot] = (
                qty + line.quantity,
                _money(rev + Decimal(line.line_total)),
            )
    top_items = [
        TopItemMetric(item_name=name, quantity_sold=qty, revenue=rev)
        for name, (qty, rev) in sorted(
            item_totals.items(),
            key=lambda entry: entry[1][0],
            reverse=True,
        )[:5]
    ]

    date_str = local_now.date().isoformat()
    lines = [
        f"*{restaurant_name} — EOD Summary ({date_str})*",
        f"Orders: {len(orders)} (Completed: {completed_orders}, Cancelled: {cancelled_orders})",
        f"Gross Revenue: INR {gross_rev}",
        f"Discounts: INR {discounts}",
        f"Net Revenue: INR {net_rev}",
        f"Cash: INR {cash_total} | UPI: INR {upi_total} | Card: INR {card_total}",
        f"Low-Stock Alerts: {low_stock_count} | Delayed Kitchen Tickets: {delayed_kds_count}",
    ]
    if top_items:
        lines.append("Top Dishes:")
        for idx, item in enumerate(top_items, start=1):
            lines.append(f"{idx}. {item.item_name} ({item.quantity_sold} sold)")
    lines.append("")
    lines.append("DineOs, powered by TechmastersInnovation.")

    return EodSummaryResponse(
        report_date=date_str,
        restaurant_name=restaurant_name,
        total_orders=len(orders),
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        gross_revenue=gross_rev,
        discounts=discounts,
        net_revenue=net_rev,
        cash_total=cash_total,
        upi_total=upi_total,
        card_total=card_total,
        low_stock_count=low_stock_count,
        delayed_kds_count=delayed_kds_count,
        top_items=top_items,
        whatsapp_message="\n".join(lines),
    )
