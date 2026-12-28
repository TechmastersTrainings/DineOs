import io
import json
import secrets
import urllib.parse
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

import qrcode
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.billing import Invoice, PaymentRecord
from app.models.enums import OrderStatus, ServiceRequestType, TableStatus
from app.models.menu import (
    CustomerOrder,
    CustomerOrderItem,
    MenuItem,
    ServiceRequest,
)
from app.models.tables import DiningTable, TableSession
from app.models.tenant import Restaurant
from app.modules.waiter.schemas import (
    WaiterAddItemsRequest,
    WaiterCollectPaymentResponse,
    WaiterEditOrderItemInput,
    WaiterOpenTableResponse,
    WaiterOrderAddItemsResponse,
    WaiterSummaryResponse,
    WaiterTableBillInfoResponse,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def get_waiter_summary(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> WaiterSummaryResponse:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    tables = list(
        db.scalars(
            select(DiningTable).where(
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.branch_id == branch_id,
                DiningTable.is_active.is_(True),
            )
        ).all()
    )
    assigned = [t for t in tables if t.assigned_waiter_id == actor.user.id]
    assigned_table_ids = {t.id for t in assigned}
    available = [t for t in tables if t.status == TableStatus.AVAILABLE]

    all_orders = list(
        db.scalars(
            select(CustomerOrder).where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.branch_id == branch_id,
                CustomerOrder.status != OrderStatus.CANCELLED,
            )
        ).all()
    )
    orders = [
        o
        for o in all_orders
        if o.assigned_waiter_id == actor.user.id or o.table_id in assigned_table_ids
    ]
    active = [
        o
        for o in orders
        if o.status in {OrderStatus.PENDING, OrderStatus.ACCEPTED, OrderStatus.PREPARING}
    ]
    ready = [o for o in orders if o.status == OrderStatus.READY]
    served = [o for o in orders if o.status in {OrderStatus.SERVED, OrderStatus.COMPLETED}]

    durations: list[float] = []
    for o in served:
        start = _as_utc(o.created_at)
        end = _as_utc(o.updated_at)
        if start and end and end >= start:
            durations.append((end - start).total_seconds() / 60.0)
    avg_service = round(sum(durations) / len(durations), 1) if durations else 0.0

    open_reqs_q = select(ServiceRequest.id).where(
        ServiceRequest.restaurant_id == restaurant_id,
        ServiceRequest.branch_id == branch_id,
        ServiceRequest.status == "OPEN",
    )
    if assigned_table_ids:
        open_reqs = list(
            db.scalars(open_reqs_q.where(ServiceRequest.table_id.in_(assigned_table_ids))).all()
        )
    else:
        open_reqs = []

    return WaiterSummaryResponse(
        assigned_tables_count=len(assigned),
        available_tables_count=len(available),
        active_orders_count=len(active),
        ready_to_serve_count=len(ready),
        open_service_requests_count=len(open_reqs),
        completed_or_served_count=len(served),
        average_service_minutes=avg_service,
    )


def get_my_tables(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[DiningTable]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(DiningTable)
            .where(
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.branch_id == branch_id,
                DiningTable.assigned_waiter_id == actor.user.id,
            )
            .order_by(DiningTable.table_number.asc())
        ).all()
    )


def get_open_tables(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[WaiterOpenTableResponse]:
    """List active unassigned tables with any seated customer waiting for a waiter."""
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    tables = list(
        db.scalars(
            select(DiningTable)
            .where(
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.branch_id == branch_id,
                DiningTable.is_active.is_(True),
                DiningTable.assigned_waiter_id.is_(None),
            )
            .order_by(DiningTable.table_number.asc())
        ).all()
    )
    # Show occupied tables first so waiters accept waiting guests immediately
    tables.sort(key=lambda t: (0 if t.status != TableStatus.AVAILABLE else 1, t.table_number))
    table_ids = [t.id for t in tables]
    guest_by_table: dict[uuid.UUID, str | None] = {}
    if table_ids:
        sessions = list(
            db.scalars(
                select(TableSession)
                .where(
                    TableSession.table_id.in_(table_ids),
                    TableSession.status == "ACTIVE",
                )
                .order_by(TableSession.opened_at.desc())
            ).all()
        )
        for sess in sessions:
            if sess.table_id not in guest_by_table and sess.customer_name:
                guest_by_table[sess.table_id] = sess.customer_name

    return [
        WaiterOpenTableResponse(
            id=t.id,
            table_number=t.table_number,
            capacity=t.capacity,
            status=t.status.value,
            customer_name=guest_by_table.get(t.id),
        )
        for t in tables
    ]


def claim_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    """Atomically lock an unassigned table to the signed-in waiter."""
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    exists = db.scalar(
        select(DiningTable.id).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
            DiningTable.is_active.is_(True),
        )
    )
    if exists is None:
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")

    result = db.execute(
        update(DiningTable)
        .where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
            DiningTable.assigned_waiter_id.is_(None),
        )
        .values(assigned_waiter_id=actor.user.id)
    )
    if result.rowcount == 0:
        db.rollback()
        raise AppError(
            message="This table has already been claimed by another waiter.",
            status_code=409,
            code="TABLE_ALREADY_CLAIMED",
        )

    # Also assign any active unassigned orders on this table to this waiter
    db.execute(
        update(CustomerOrder)
        .where(
            CustomerOrder.table_id == table_id,
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
            CustomerOrder.assigned_waiter_id.is_(None),
            CustomerOrder.status.in_(
                (
                    OrderStatus.PENDING,
                    OrderStatus.ACCEPTED,
                    OrderStatus.PREPARING,
                    OrderStatus.READY,
                    OrderStatus.SERVED,
                )
            ),
        )
        .values(assigned_waiter_id=actor.user.id)
    )

    table = db.get(DiningTable, table_id)
    if table is None:
        db.rollback()
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")

    record_audit_log(
        db,
        action="waiter.table_claimed",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"table_number": table.table_number},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def add_items_to_existing_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: WaiterAddItemsRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> WaiterOrderAddItemsResponse:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = db.scalar(
        select(CustomerOrder)
        .where(
            CustomerOrder.id == order_id,
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
        )
        .options(selectinload(CustomerOrder.items))
    )
    if order is None:
        raise AppError(message="Order not found.", status_code=404, code="ORDER_NOT_FOUND")
    if order.status in {OrderStatus.COMPLETED, OrderStatus.CANCELLED}:
        raise AppError(
            message="Cannot add items to a completed or cancelled order.",
            status_code=409,
            code="ORDER_CLOSED",
        )

    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    added_subtotal = Decimal("0.00")
    for line in payload.items:
        menu_item = db.scalar(
            select(MenuItem)
            .where(
                MenuItem.id == line.menu_item_id,
                MenuItem.restaurant_id == restaurant_id,
                MenuItem.is_available.is_(True),
            )
            .options(selectinload(MenuItem.variants), selectinload(MenuItem.addons))
        )
        if menu_item is None:
            raise AppError(
                message="One or more selected items are unavailable.",
                status_code=400,
                code="MENU_ITEM_UNAVAILABLE",
            )
        unit_price = Decimal(menu_item.base_price)
        variant_name: str | None = None
        if line.variant_id is not None:
            variant = next((v for v in menu_item.variants if v.id == line.variant_id), None)
            if variant is None:
                raise AppError(message="Invalid variant selected.", status_code=400)
            unit_price += Decimal(variant.price_delta)
            variant_name = variant.name

        selected_addons = []
        if line.addon_ids:
            addon_map = {a.id: a for a in menu_item.addons if a.is_available}
            for aid in line.addon_ids:
                addon = addon_map.get(aid)
                if addon is None:
                    raise AppError(message="Invalid add-on selected.", status_code=400)
                unit_price += Decimal(addon.price)
                selected_addons.append({"name": addon.name, "price": str(addon.price)})

        unit_price = _money(unit_price)
        line_total = _money(unit_price * line.quantity)
        added_subtotal += line_total
        db.add(
            CustomerOrderItem(
                order_id=order.id,
                menu_item_id=menu_item.id,
                item_name_snapshot=menu_item.name,
                variant_name_snapshot=variant_name,
                addons_snapshot_json=json.dumps(selected_addons) if selected_addons else None,
                quantity=line.quantity,
                served_quantity=0,
                unit_price=unit_price,
                line_total=line_total,
                special_instructions=line.special_instructions,
            )
        )

    new_subtotal = _money(Decimal(order.subtotal_amount) + added_subtotal)
    tax_rate = (Decimal(restaurant.cgst_percent) + Decimal(restaurant.sgst_percent)) / Decimal(100)
    tax_amount = (
        Decimal("0.00") if restaurant.prices_include_tax else _money(new_subtotal * tax_rate)
    )
    order.subtotal_amount = new_subtotal
    order.tax_amount = tax_amount
    order.total_amount = _money(new_subtotal + tax_amount)

    record_audit_log(
        db,
        action="waiter.order_items_added",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"added_count": len(payload.items)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(order)
    return WaiterOrderAddItemsResponse(
        order_id=order.id,
        order_number=order.order_number,
        subtotal_amount=order.subtotal_amount,
        tax_amount=order.tax_amount,
        total_amount=order.total_amount,
        items_count=len(order.items),
    )


def request_table_bill(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    note: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> ServiceRequest:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
        )
    )
    if table is None:
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")

    table.status = TableStatus.BILL_REQUESTED
    req = ServiceRequest(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table.id,
        request_type=ServiceRequestType.BILL,
        status="OPEN",
        note=note.strip() if note else f"Bill requested by {actor.user.full_name}",
    )
    db.add(req)
    db.flush()
    record_audit_log(
        db,
        action="waiter.bill_requested",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(req)
    return req


def _normalize_whatsapp_digits(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 10:
        return f"91{digits}"
    return digits if len(digits) >= 10 else None


def _get_table_and_unpaid_orders(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
) -> tuple[DiningTable, Restaurant, TableSession | None, list[CustomerOrder]]:
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
        )
    )
    if table is None:
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    orders_q = (
        select(CustomerOrder)
        .where(
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
            CustomerOrder.table_id == table.id,
            CustomerOrder.status.notin_([OrderStatus.CANCELLED, OrderStatus.COMPLETED]),
        )
        .options(selectinload(CustomerOrder.items))
        .order_by(CustomerOrder.created_at.asc())
    )
    orders = list(db.scalars(orders_q).all())
    return table, restaurant, session, orders


def get_table_bill_info(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> WaiterTableBillInfoResponse:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table, restaurant, session, orders = _get_table_and_unpaid_orders(
        db, restaurant_id=restaurant_id, branch_id=branch_id, table_id=table_id
    )
    subtotal = _money(sum((Decimal(o.subtotal_amount) for o in orders), Decimal("0.00")))
    tax = _money(sum((Decimal(o.tax_amount) for o in orders), Decimal("0.00")))
    total = _money(sum((Decimal(o.total_amount) for o in orders), Decimal("0.00")))

    items_summary: list[dict[str, object]] = []
    for o in orders:
        for line in o.items:
            items_summary.append(
                {
                    "name": line.item_name_snapshot,
                    "qty": line.quantity,
                    "line_total": str(line.line_total),
                }
            )

    upi_uri: str | None = None
    if restaurant.upi_id and total > Decimal("0.00"):
        pa = urllib.parse.quote(restaurant.upi_id.strip())
        pn = urllib.parse.quote(restaurant.name.strip())
        tn = urllib.parse.quote(f"Table {table.table_number} Bill")
        upi_uri = f"upi://pay?pa={pa}&pn={pn}&am={total}&cu=INR&tn={tn}"

    return WaiterTableBillInfoResponse(
        table_id=table.id,
        table_number=table.table_number,
        restaurant_name=restaurant.name,
        upi_id=restaurant.upi_id,
        customer_name=session.customer_name if session else None,
        customer_phone=session.customer_phone if session else None,
        unpaid_orders_count=len(orders),
        subtotal_amount=subtotal,
        tax_amount=tax,
        total_amount=total,
        upi_uri=upi_uri,
        items=items_summary,
    )


def build_table_upi_qr_png(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> bytes:
    """Generate a real scannable UPI payment QR PNG for the table's pending total."""
    info = get_table_bill_info(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        actor=actor,
    )
    if not info.upi_uri:
        # Fallback payload when owner has not configured a UPI ID yet
        payload = (
            f"DineOS | {info.restaurant_name} | "
            f"Table {info.table_number} | Amount: INR {info.total_amount}"
        )
    else:
        payload = info.upi_uri

    qr = qrcode.QRCode(version=None, box_size=8, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0C1118", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def collect_table_payment(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    method: str,
    customer_name: str | None,
    customer_phone: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> WaiterCollectPaymentResponse:
    """Mark table orders paid (CASH or UPI), create invoices/payments, return WhatsApp receipt."""
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table, restaurant, session, orders = _get_table_and_unpaid_orders(
        db, restaurant_id=restaurant_id, branch_id=branch_id, table_id=table_id
    )
    if not orders:
        raise AppError(
            message="No unpaid orders found for this table.",
            status_code=400,
            code="NO_UNPAID_ORDERS",
        )

    final_name = (customer_name or (session.customer_name if session else None) or "Guest").strip()
    final_phone = (customer_phone or (session.customer_phone if session else None) or "").strip()
    if session is not None:
        if customer_name:
            session.customer_name = final_name
        if customer_phone:
            session.customer_phone = final_phone

    total_collected = Decimal("0.00")
    receipt_lines = [
        f"*{restaurant.name}*",
        f"Receipt — Table {table.table_number}",
        f"Guest: {final_name}",
        f"Date: {datetime.now(UTC).strftime('%d %b %Y, %H:%M UTC')}",
        "------------------------",
    ]
    subtotal_all = Decimal("0.00")
    tax_all = Decimal("0.00")

    for order in orders:
        inv = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
        if inv is None:
            inv_num = f"INV-{datetime.now(UTC).strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
            half_tax = _money(Decimal(order.tax_amount) / Decimal("2"))
            inv = Invoice(
                restaurant_id=restaurant_id,
                branch_id=branch_id,
                order_id=order.id,
                invoice_number=inv_num,
                order_type="DINE_IN",
                subtotal_amount=order.subtotal_amount,
                discount_amount=Decimal("0.00"),
                service_charge_amount=Decimal("0.00"),
                cgst_amount=half_tax,
                sgst_amount=_money(Decimal(order.tax_amount) - half_tax),
                total_amount=order.total_amount,
                paid_amount=Decimal("0.00"),
                refunded_amount=Decimal("0.00"),
                status="UNPAID",
                issued_by_user_id=actor.user.id,
            )
            db.add(inv)
            db.flush()

        due = _money(Decimal(inv.total_amount) - Decimal(inv.paid_amount))
        if due > Decimal("0.00"):
            ref = f"WTR-{method}-{secrets.token_hex(4).upper()}"
            db.add(
                PaymentRecord(
                    restaurant_id=restaurant_id,
                    branch_id=branch_id,
                    invoice_id=inv.id,
                    method=method,
                    amount=due,
                    transaction_ref=ref,
                    status="CONFIRMED",
                    recorded_by_user_id=actor.user.id,
                )
            )
            inv.paid_amount = inv.total_amount
            inv.status = "PAID"
            total_collected += due

        subtotal_all += Decimal(order.subtotal_amount)
        tax_all += Decimal(order.tax_amount)
        for line in order.items:
            receipt_lines.append(f"{line.quantity}x {line.item_name_snapshot} — ₹{line.line_total}")
        order.status = OrderStatus.COMPLETED

    total_collected = _money(total_collected)
    receipt_lines.extend(
        [
            "------------------------",
            f"Subtotal: ₹{_money(subtotal_all)}",
            f"GST: ₹{_money(tax_all)}",
            f"*Total Paid ({method}): ₹{total_collected}*",
            "Thank you for dining with us!",
            "",
            "DineOs, powered by TechmastersInnovation.",
        ]
    )
    receipt_text = "\n".join(receipt_lines)

    wa_digits = _normalize_whatsapp_digits(final_phone)
    whatsapp_url = (
        f"https://wa.me/{wa_digits}?text={urllib.parse.quote(receipt_text)}" if wa_digits else None
    )

    table.status = TableStatus.AVAILABLE
    table.assigned_waiter_id = None
    if session is not None:
        session.status = "CLOSED"
        session.closed_at = datetime.now(UTC)
    record_audit_log(
        db,
        action="waiter.payment_collected",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"method": method, "amount": str(total_collected), "orders": len(orders)},
        ip_address=ip_address,
    )
    db.commit()

    return WaiterCollectPaymentResponse(
        table_id=table.id,
        table_number=table.table_number,
        payment_method=method,
        amount_collected=total_collected,
        orders_settled=len(orders),
        customer_name=final_name,
        customer_phone=final_phone or None,
        receipt_text=receipt_text,
        whatsapp_url=whatsapp_url,
    )


def free_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    """Close active table session and mark the dining table AVAILABLE."""
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
        )
    )
    if table is None:
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")

    now = datetime.now(UTC)
    active_sessions = db.scalars(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    ).all()
    for session in active_sessions:
        session.status = "CLOSED"
        session.closed_at = now

    table.status = TableStatus.AVAILABLE
    record_audit_log(
        db,
        action="waiter.table_freed",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def edit_order_items(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    items: list[WaiterEditOrderItemInput],
    special_instructions: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> WaiterOrderAddItemsResponse:
    """Update item quantities, remove items (qty=0), or add dishes on an open order."""
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = db.scalar(
        select(CustomerOrder)
        .where(
            CustomerOrder.id == order_id,
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
        )
        .options(selectinload(CustomerOrder.items))
    )
    if order is None:
        raise AppError(message="Order not found.", status_code=404, code="ORDER_NOT_FOUND")
    if order.status in {OrderStatus.COMPLETED, OrderStatus.CANCELLED}:
        raise AppError(
            message="Completed or cancelled orders cannot be edited.",
            status_code=409,
            code="ORDER_LOCKED",
        )

    existing_map = {line.id: line for line in order.items}
    for entry in items:
        if entry.order_item_id is not None:
            line = existing_map.get(entry.order_item_id)
            if line is None:
                continue
            if entry.quantity == 0:
                db.delete(line)
            else:
                line.quantity = entry.quantity
                line.line_total = _money(Decimal(line.unit_price) * entry.quantity)
        elif entry.menu_item_id is not None and entry.quantity > 0:
            menu_item = db.scalar(
                select(MenuItem).where(
                    MenuItem.id == entry.menu_item_id,
                    MenuItem.restaurant_id == restaurant_id,
                    MenuItem.is_available.is_(True),
                )
            )
            if menu_item is None:
                raise AppError(
                    message="Selected menu item is unavailable.",
                    status_code=400,
                    code="MENU_ITEM_UNAVAILABLE",
                )
            unit_price = _money(Decimal(menu_item.base_price))
            db.add(
                CustomerOrderItem(
                    order_id=order.id,
                    menu_item_id=menu_item.id,
                    item_name_snapshot=menu_item.name,
                    quantity=entry.quantity,
                    unit_price=unit_price,
                    line_total=_money(unit_price * entry.quantity),
                )
            )

    if special_instructions is not None:
        order.special_instructions = special_instructions.strip() or None

    db.flush()
    db.refresh(order, attribute_names=["items"])
    if not order.items:
        raise AppError(
            message="An order must keep at least one item. Cancel the order instead.",
            status_code=400,
            code="EMPTY_ORDER",
        )

    restaurant = db.get(Restaurant, restaurant_id)
    assert restaurant is not None
    subtotal = _money(sum((Decimal(line.line_total) for line in order.items), Decimal("0.00")))
    tax_rate = (Decimal(restaurant.cgst_percent) + Decimal(restaurant.sgst_percent)) / Decimal(100)
    tax = Decimal("0.00") if restaurant.prices_include_tax else _money(subtotal * tax_rate)
    order.subtotal_amount = subtotal
    order.tax_amount = tax
    order.total_amount = _money(subtotal + tax)

    record_audit_log(
        db,
        action="waiter.order_edited",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"items_count": len(order.items), "total": str(order.total_amount)},
        ip_address=ip_address,
    )
    db.commit()
    return WaiterOrderAddItemsResponse(
        order_id=order.id,
        order_number=order.order_number,
        subtotal_amount=order.subtotal_amount,
        tax_amount=order.tax_amount,
        total_amount=order.total_amount,
        items_count=len(order.items),
    )
