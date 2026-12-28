import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.auth import User
from app.models.enums import OrderStatus, UserRole
from app.models.menu import CustomerOrder, OrderStatusHistory
from app.models.notifications import NotificationRecord
from app.modules.kds.schemas import (
    KdsItemResponse,
    KdsOrderResponse,
    KdsPerformanceResponse,
    KdsSlaCheckResponse,
)

DELAY_THRESHOLD_MINUTES = 15
PRIORITY_RANK = {"URGENT": 0, "HIGH": 1, "NORMAL": 2}
ACTIVE_KDS_STATUSES = (OrderStatus.PENDING, OrderStatus.ACCEPTED, OrderStatus.PREPARING)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _ensure_kds_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Kitchen Display System is restricted to authorized managers and owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _to_kds_order(order: CustomerOrder, *, now: datetime) -> KdsOrderResponse:
    ref = _as_utc(order.prep_started_at) or _as_utc(order.created_at) or now
    elapsed = max(0.0, round((now - ref).total_seconds() / 60.0, 1))
    is_delayed = order.status in ACTIVE_KDS_STATUSES and elapsed >= DELAY_THRESHOLD_MINUTES
    return KdsOrderResponse(
        id=order.id,
        order_number=order.order_number,
        source=order.source,
        priority=order.priority,
        status=order.status,
        created_at=_as_utc(order.created_at) or now,
        prep_started_at=_as_utc(order.prep_started_at),
        ready_at=_as_utc(order.ready_at),
        elapsed_minutes=elapsed,
        is_delayed=is_delayed,
        special_instructions=order.special_instructions,
        items=[
            KdsItemResponse(
                id=item.id,
                item_name=item.item_name_snapshot,
                variant_name=item.variant_name_snapshot,
                quantity=item.quantity,
                station=item.station,
                prep_status=item.prep_status,
                special_instructions=item.special_instructions,
            )
            for item in order.items
        ],
    )


def get_kds_queue(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    station: str | None = None,
) -> list[KdsOrderResponse]:
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

    orders = list(
        db.scalars(
            select(CustomerOrder)
            .where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.branch_id == branch_id,
                CustomerOrder.status.in_(ACTIVE_KDS_STATUSES),
            )
            .options(selectinload(CustomerOrder.items))
        ).all()
    )

    if station:
        target = station.upper()
        orders = [o for o in orders if any(i.station == target for i in o.items)]

    orders.sort(
        key=lambda o: (
            PRIORITY_RANK.get(o.priority, 2),
            _as_utc(o.created_at) or now,
        )
    )
    return [_to_kds_order(o, now=now) for o in orders]


def accept_kds_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> KdsOrderResponse:
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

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
    if order.status != OrderStatus.PENDING:
        raise AppError(
            message=f"Only PENDING orders can be accepted in KDS (current: {order.status.value}).",
            status_code=409,
            code="INVALID_ORDER_TRANSITION",
        )

    order.status = OrderStatus.ACCEPTED
    order.prep_started_at = now
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=OrderStatus.PENDING.value,
            to_status=OrderStatus.ACCEPTED.value,
            changed_by_user_id=actor.user.id,
            reason="Accepted in Kitchen Display System",
        )
    )
    record_audit_log(
        db,
        action="kds.order_accepted",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(order)
    return _to_kds_order(order, now=now)


def update_kds_item_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    prep_status: str,
    station: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> KdsOrderResponse:
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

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
    item = next((i for i in order.items if i.id == item_id), None)
    if item is None:
        raise AppError(message="Order item not found.", status_code=404, code="ITEM_NOT_FOUND")

    if station:
        item.station = station
    item.prep_status = prep_status

    if order.prep_started_at is None and prep_status in {"PREPARING", "READY"}:
        order.prep_started_at = now

    old_status = order.status
    if prep_status == "PREPARING" and order.status in {OrderStatus.PENDING, OrderStatus.ACCEPTED}:
        order.status = OrderStatus.PREPARING
    elif order.items and all(i.prep_status == "READY" for i in order.items):
        order.status = OrderStatus.READY
        order.ready_at = now

    if order.status != old_status:
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=old_status.value,
                to_status=order.status.value,
                changed_by_user_id=actor.user.id,
                reason="Updated from Kitchen Display System",
            )
        )

    record_audit_log(
        db,
        action="kds.item_status_updated",
        resource_type="order_item",
        resource_id=item.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"prep_status": prep_status, "station": item.station},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(order)
    return _to_kds_order(order, now=now)


def mark_all_kds_items_ready(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> KdsOrderResponse:
    """Atomically mark every item on an order READY and transition the order to READY."""
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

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
    if order.status not in ACTIVE_KDS_STATUSES:
        raise AppError(
            message=f"Order cannot be marked ready from status {order.status.value}.",
            status_code=409,
            code="INVALID_ORDER_TRANSITION",
        )

    if order.prep_started_at is None:
        order.prep_started_at = now
    for item in order.items:
        item.prep_status = "READY"

    old_status = order.status
    order.status = OrderStatus.READY
    order.ready_at = now
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=old_status.value,
            to_status=OrderStatus.READY.value,
            changed_by_user_id=actor.user.id,
            reason="All items marked ready in Kitchen Display System",
        )
    )
    record_audit_log(
        db,
        action="kds.order_marked_ready",
        resource_type="order",
        resource_id=order.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(order)
    return _to_kds_order(order, now=now)


def get_kds_performance(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> KdsPerformanceResponse:
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

    all_orders = list(
        db.scalars(
            select(CustomerOrder)
            .where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.branch_id == branch_id,
                CustomerOrder.status != OrderStatus.CANCELLED,
            )
            .options(selectinload(CustomerOrder.items))
        ).all()
    )

    active = [o for o in all_orders if o.status in ACTIVE_KDS_STATUSES]
    delayed = 0
    station_counts: dict[str, int] = {}
    for o in active:
        ref = _as_utc(o.prep_started_at) or _as_utc(o.created_at) or now
        if (now - ref).total_seconds() / 60.0 >= DELAY_THRESHOLD_MINUTES:
            delayed += 1
        for item in o.items:
            if item.prep_status != "READY":
                station_counts[item.station] = station_counts.get(item.station, 0) + item.quantity

    done = [
        o
        for o in all_orders
        if o.status in {OrderStatus.READY, OrderStatus.SERVED, OrderStatus.COMPLETED}
    ]
    prep_durations: list[float] = []
    for o in done:
        start = _as_utc(o.prep_started_at) or _as_utc(o.created_at)
        end = _as_utc(o.ready_at)
        if start and end and end >= start:
            prep_durations.append((end - start).total_seconds() / 60.0)

    avg_prep = round(sum(prep_durations) / len(prep_durations), 1) if prep_durations else 0.0
    return KdsPerformanceResponse(
        active_queue_count=len(active),
        delayed_order_count=delayed,
        ready_or_completed_count=len(done),
        average_prep_minutes=avg_prep,
        delay_threshold_minutes=DELAY_THRESHOLD_MINUTES,
        station_counts=station_counts,
    )


def check_and_escalate_sla(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> KdsSlaCheckResponse:
    """Detect delayed kitchen tickets and escalate deduplicated alerts to Owners/Managers."""
    _ensure_kds_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)

    active_orders = list(
        db.scalars(
            select(CustomerOrder).where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.branch_id == branch_id,
                CustomerOrder.status.in_(ACTIVE_KDS_STATUSES),
            )
        ).all()
    )

    delayed_orders: list[tuple[CustomerOrder, int]] = []
    for order in active_orders:
        # Unreviewed QR orders sit with the waiter before entering kitchen SLA.
        if order.source == "QR" and order.status == OrderStatus.PENDING:
            continue
        ref = _as_utc(order.prep_started_at) or _as_utc(order.created_at) or now
        elapsed_mins = int(max(0.0, (now - ref).total_seconds() / 60.0))
        if elapsed_mins >= DELAY_THRESHOLD_MINUTES:
            delayed_orders.append((order, elapsed_mins))

    if not delayed_orders:
        return KdsSlaCheckResponse(delayed_count=0, alerts_sent=0, delayed_order_numbers=[])

    recipients = list(
        db.scalars(
            select(User).where(
                User.restaurant_id == restaurant_id,
                User.role.in_((UserRole.OWNER, UserRole.MANAGER)),
                User.is_active.is_(True),
            )
        ).all()
    )

    alerts_sent = 0
    for order, elapsed_mins in delayed_orders:
        title = f"SLA Alert: {order.order_number} delayed"
        for recipient in recipients:
            existing = db.scalar(
                select(NotificationRecord.id).where(
                    NotificationRecord.restaurant_id == restaurant_id,
                    NotificationRecord.recipient_user_id == recipient.id,
                    NotificationRecord.title == title,
                    NotificationRecord.is_read.is_(False),
                )
            )
            if existing is not None:
                continue
            db.add(
                NotificationRecord(
                    restaurant_id=restaurant_id,
                    recipient_user_id=recipient.id,
                    channel="IN_APP",
                    priority="HIGH",
                    title=title,
                    body=(
                        f"Order {order.order_number} has been in {order.status.value} "
                        f"for {elapsed_mins} min (SLA limit: {DELAY_THRESHOLD_MINUTES} min)."
                    ),
                    delivery_status="DELIVERED",
                )
            )
            alerts_sent += 1

    if alerts_sent > 0:
        db.commit()

    return KdsSlaCheckResponse(
        delayed_count=len(delayed_orders),
        alerts_sent=alerts_sent,
        delayed_order_numbers=[o.order_number for o, _ in delayed_orders],
    )
