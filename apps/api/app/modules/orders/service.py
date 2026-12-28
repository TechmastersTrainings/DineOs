import json
import secrets
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.auth import User
from app.models.enums import OrderStatus, TableStatus, UserRole
from app.models.menu import (
    CustomerOrder,
    CustomerOrderItem,
    MenuItem,
    OrderStatusHistory,
    ServiceRequest,
)
from app.models.tables import DiningTable
from app.models.tenant import Restaurant
from app.modules.orders.schemas import StaffOrderCreateRequest

# Strict forward order lifecycle transitions; CANCELLED allowed before COMPLETED.
ALLOWED_ORDER_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.PENDING: frozenset({OrderStatus.ACCEPTED, OrderStatus.CANCELLED}),
    OrderStatus.ACCEPTED: frozenset({OrderStatus.PREPARING, OrderStatus.CANCELLED}),
    OrderStatus.PREPARING: frozenset({OrderStatus.READY, OrderStatus.CANCELLED}),
    OrderStatus.READY: frozenset({OrderStatus.SERVED, OrderStatus.CANCELLED}),
    OrderStatus.SERVED: frozenset({OrderStatus.COMPLETED, OrderStatus.CANCELLED}),
    OrderStatus.COMPLETED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
}


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _load_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
) -> CustomerOrder:
    order = db.scalar(
        select(CustomerOrder)
        .where(
            CustomerOrder.id == order_id,
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
        )
        .options(
            selectinload(CustomerOrder.items),
            selectinload(CustomerOrder.status_history),
        )
    )
    if order is None:
        raise AppError(message="Order not found.", status_code=404, code="ORDER_NOT_FOUND")
    return order


def _validate_waiter(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    waiter_id: uuid.UUID | None,
) -> None:
    if waiter_id is None:
        return
    waiter = db.scalar(
        select(User).where(
            User.id == waiter_id,
            User.restaurant_id == restaurant_id,
            User.role == UserRole.WAITER,
            User.is_active.is_(True),
        )
    )
    if waiter is None:
        raise AppError(
            message="Assigned waiter must be an active waiter in this restaurant.",
            status_code=400,
            code="INVALID_WAITER",
        )


def create_staff_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: StaffOrderCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerOrder:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404, code="NOT_FOUND")

    if payload.idempotency_key:
        existing = db.scalar(
            select(CustomerOrder)
            .where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.idempotency_key == payload.idempotency_key,
            )
            .options(
                selectinload(CustomerOrder.items),
                selectinload(CustomerOrder.status_history),
            )
        )
        if existing is not None:
            return existing

    if payload.table_id is not None:
        table = db.scalar(
            select(DiningTable).where(
                DiningTable.id == payload.table_id,
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.branch_id == branch_id,
            )
        )
        if table is None:
            raise AppError(message="Table not found in this branch.", status_code=404)
        if table.status == TableStatus.AVAILABLE:
            table.status = TableStatus.OCCUPIED

    _validate_waiter(db, restaurant_id=restaurant_id, waiter_id=payload.assigned_waiter_id)

    order_number = (
        f"{restaurant.order_number_prefix}-{datetime.now(UTC).strftime('%y%m%d')}-"
        f"{secrets.token_hex(3).upper()}"
    )
    order = CustomerOrder(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=payload.table_id,
        order_number=order_number,
        idempotency_key=payload.idempotency_key,
        source="STAFF",
        priority=payload.priority,
        assigned_waiter_id=payload.assigned_waiter_id
        or (actor.user.id if actor.role == UserRole.WAITER else None),
        status=OrderStatus.PENDING,
        special_instructions=payload.special_instructions,
    )
    db.add(order)
    db.flush()

    subtotal = Decimal("0.00")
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
                message="One or more menu items are unavailable.",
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
        subtotal += line_total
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

    tax_rate = (Decimal(restaurant.cgst_percent) + Decimal(restaurant.sgst_percent)) / Decimal(100)
    tax_amount = Decimal("0.00") if restaurant.prices_include_tax else _money(subtotal * tax_rate)
    order.subtotal_amount = _money(subtotal)
    order.tax_amount = tax_amount
    order.total_amount = _money(subtotal + tax_amount)

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status=OrderStatus.PENDING.value,
            changed_by_user_id=actor.user.id,
            reason="Order created by staff",
        )
    )
    record_audit_log(
        db,
        action="orders.created",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"order_number": order.order_number},
        ip_address=ip_address,
    )
    db.commit()
    return _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order.id)


def list_branch_orders(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    status: OrderStatus | None = None,
    table_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[CustomerOrder]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    capped = max(1, min(limit, 100))
    query = (
        select(CustomerOrder)
        .where(
            CustomerOrder.restaurant_id == restaurant_id,
            CustomerOrder.branch_id == branch_id,
        )
        .options(
            selectinload(CustomerOrder.items),
            selectinload(CustomerOrder.status_history),
        )
        .order_by(CustomerOrder.created_at.desc())
        .limit(capped)
    )
    if status is not None:
        query = query.where(CustomerOrder.status == status)
    if table_id is not None:
        query = query.where(CustomerOrder.table_id == table_id)
    if actor.role == UserRole.WAITER:
        my_table_ids = list(
            db.scalars(
                select(DiningTable.id).where(
                    DiningTable.restaurant_id == restaurant_id,
                    DiningTable.branch_id == branch_id,
                    DiningTable.assigned_waiter_id == actor.user.id,
                )
            ).all()
        )
        if my_table_ids:
            query = query.where(
                (CustomerOrder.assigned_waiter_id == actor.user.id)
                | (CustomerOrder.table_id.in_(my_table_ids))
            )
        else:
            query = query.where(CustomerOrder.assigned_waiter_id == actor.user.id)
    return list(db.scalars(query).all())


def transition_order_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    next_status: OrderStatus,
    reason: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerOrder:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order_id)

    allowed = ALLOWED_ORDER_TRANSITIONS.get(order.status, frozenset())
    if next_status not in allowed:
        raise AppError(
            message=f"Cannot transition order from {order.status.value} to {next_status.value}.",
            status_code=409,
            code="INVALID_ORDER_TRANSITION",
        )

    if next_status == OrderStatus.CANCELLED:
        if actor.role == UserRole.WAITER:
            raise AppError(
                message="Only Managers or Owners can cancel orders.",
                status_code=403,
                code="FORBIDDEN",
            )
        if not reason or not reason.strip():
            raise AppError(
                message="A cancellation reason is required.",
                status_code=400,
                code="CANCELLATION_REASON_REQUIRED",
            )
        order.cancellation_reason = reason.strip()

    old_status = order.status
    order.status = next_status
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=old_status.value,
            to_status=next_status.value,
            changed_by_user_id=actor.user.id,
            reason=reason.strip() if reason else None,
        )
    )
    record_audit_log(
        db,
        action="orders.status_changed",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"from": old_status.value, "to": next_status.value},
        ip_address=ip_address,
    )
    db.commit()
    return _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order.id)


def assign_order_waiter(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    waiter_id: uuid.UUID | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerOrder:
    if actor.role == UserRole.WAITER:
        raise AppError(message="Waiters cannot reassign orders.", status_code=403)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order_id)
    _validate_waiter(db, restaurant_id=restaurant_id, waiter_id=waiter_id)
    order.assigned_waiter_id = waiter_id

    record_audit_log(
        db,
        action="orders.waiter_assigned",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order.id)


def transfer_order_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    target_table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerOrder:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order_id)
    target = db.scalar(
        select(DiningTable).where(
            DiningTable.id == target_table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
        )
    )
    if target is None:
        raise AppError(message="Target table not found in this branch.", status_code=404)
    order.table_id = target.id
    if target.status == TableStatus.AVAILABLE:
        target.status = TableStatus.OCCUPIED

    record_audit_log(
        db,
        action="orders.transferred",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"target_table": target.table_number},
        ip_address=ip_address,
    )
    db.commit()
    return _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order.id)


def serve_order_item(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    served_quantity: int,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> CustomerOrder:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    order = _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order_id)
    item = next((i for i in order.items if i.id == item_id), None)
    if item is None:
        raise AppError(message="Order item not found.", status_code=404, code="ITEM_NOT_FOUND")
    if served_quantity > item.quantity:
        raise AppError(
            message="Served quantity cannot exceed ordered quantity.",
            status_code=400,
            code="INVALID_SERVED_QUANTITY",
        )
    item.served_quantity = served_quantity

    if all(i.served_quantity >= i.quantity for i in order.items) and order.status in {
        OrderStatus.READY,
        OrderStatus.PREPARING,
    }:
        old_status = order.status
        order.status = OrderStatus.SERVED
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=old_status.value,
                to_status=OrderStatus.SERVED.value,
                changed_by_user_id=actor.user.id,
                reason="All items marked served",
            )
        )

    record_audit_log(
        db,
        action="orders.item_served",
        resource_type="order_item",
        resource_id=item.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"served_quantity": served_quantity},
        ip_address=ip_address,
    )
    db.commit()
    return _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order.id)


def list_service_requests(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[ServiceRequest]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(ServiceRequest)
            .where(
                ServiceRequest.restaurant_id == restaurant_id,
                ServiceRequest.branch_id == branch_id,
                ServiceRequest.status == "OPEN",
            )
            .order_by(ServiceRequest.created_at.desc())
        ).all()
    )


def resolve_service_request(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    request_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> ServiceRequest:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    req = db.scalar(
        select(ServiceRequest).where(
            ServiceRequest.id == request_id,
            ServiceRequest.restaurant_id == restaurant_id,
            ServiceRequest.branch_id == branch_id,
        )
    )
    if req is None:
        raise AppError(message="Service request not found.", status_code=404)
    req.status = "RESOLVED"
    db.commit()
    db.refresh(req)
    return req
