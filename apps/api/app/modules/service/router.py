from datetime import UTC, datetime
from decimal import Decimal
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
import qrcode
import qrcode.image.svg
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.billing import Invoice, Payment
from app.models.collaborative import (
    CartItem,
    CartItemEvent,
    OrderRound,
    SharedCart,
    TableSessionGuest,
    TableSessionPayment,
)
from app.models.foundation import Branch, Restaurant, Role, Staff, User
from app.models.operations import KitchenTicket, ServiceRequest
from app.models.ordering import (
    DiningTable,
    MenuItem,
    Order,
    OrderItem,
    OrderStatusHistory,
    TableSession,
)
from app.modules.audit.service import record_audit_log
from app.modules.realtime.hub import hub

router = APIRouter(prefix="/waiter", tags=["Waiter & Service Requests"])
GST_RATE = Decimal("0.05")


class TransferTableRequest(BaseModel):
    target_waiter_id: uuid.UUID


async def _ensure_table_unlocked_or_owned(
    db: AsyncSession, table: DiningTable, waiter_user_id: uuid.UUID
) -> None:
    if table.assigned_waiter_id and table.assigned_waiter_id != waiter_user_id:
        owner = (await db.execute(select(User).where(User.id == table.assigned_waiter_id))).scalar_one_or_none()
        owner_name = owner.full_name if owner else "another waiter"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This table is locked to {owner_name}. You can't take this for now.",
        )


class WaiterCartItemPatch(BaseModel):
    quantity: int = Field(ge=0, le=50)
    special_instructions: str | None = Field(default=None, max_length=250)


class WaiterCartItemAdd(BaseModel):
    menu_item_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=50)
    special_instructions: str | None = Field(default=None, max_length=250)


class SubmitOrderRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    notes: str | None = Field(default=None, max_length=500)


async def _get_active_session_and_cart(db: AsyncSession, restaurant_id: uuid.UUID, table_id: uuid.UUID):
    table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == table_id,
                DiningTable.restaurant_id == restaurant_id,
                DiningTable.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    session = (
        await db.execute(
            select(TableSession)
            .where(
                TableSession.table_id == table.id,
                TableSession.status != "CLOSED",
            )
            .order_by(TableSession.opened_at.desc())
        )
    ).scalars().first()
    if not session:
        return table, None, None

    cart = (
        await db.execute(
            select(SharedCart)
            .options(selectinload(SharedCart.items))
            .where(
                SharedCart.table_session_id == session.id,
                SharedCart.status.in_(["ACTIVE", "UNDER_REVIEW", "CONFIRMED"]),
                SharedCart.deleted_at.is_(None),
            )
            .order_by(SharedCart.created_at.desc())
        )
    ).scalars().first()
    return table, session, cart


def _serialize_cart(cart: SharedCart | None) -> dict | None:
    if not cart:
        return None
    items = [i for i in cart.items if i.deleted_at is None]
    subtotal = sum((Decimal(i.unit_price) * i.quantity for i in items), Decimal("0.00")).quantize(Decimal("0.01"))
    tax = (subtotal * GST_RATE).quantize(Decimal("0.01"))
    total = (subtotal + tax).quantize(Decimal("0.01"))
    return {
        "id": cart.id,
        "round_number": cart.round_number,
        "status": cart.status,
        "item_count": sum(i.quantity for i in items),
        "subtotal_amount": float(subtotal),
        "tax_amount": float(tax),
        "total_amount": float(total),
        "items": [
            {
                "id": i.id,
                "menu_item_id": i.menu_item_id,
                "item_name": i.item_name,
                "variant_name": i.variant_name,
                "unit_price": float(i.unit_price),
                "line_total": float((Decimal(i.unit_price) * i.quantity).quantize(Decimal("0.01"))),
                "quantity": i.quantity,
                "added_by_name": i.added_by_name,
                "special_instructions": i.special_instructions,
                "modified_by_waiter": i.modified_by_waiter,
            }
            for i in items
        ],
    }


@router.get("/menu-items")
async def list_waiter_menu_items(
    ctx: TenantContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(MenuItem)
            .where(
                MenuItem.restaurant_id == ctx.restaurant_id,
                MenuItem.deleted_at.is_(None),
                MenuItem.is_available.is_(True),
            )
            .order_by(MenuItem.name.asc())
        )
    ).scalars().all()
    return [
        {
            "id": m.id,
            "name": m.name,
            "base_price": float(m.base_price),
            "dietary_tag": m.dietary_tag,
        }
        for m in rows
    ]


@router.get("/overview")
async def get_waiter_overview(
    ctx: TenantContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    tables = (
        await db.execute(
            select(DiningTable)
            .where(DiningTable.restaurant_id == ctx.restaurant_id, DiningTable.deleted_at.is_(None))
            .order_by(DiningTable.table_number.asc())
        )
    ).scalars().all()

    waiter_rows = (
        await db.execute(
            select(User, Staff)
            .join(Staff, Staff.user_id == User.id)
            .join(Role, Staff.role_id == Role.id)
            .where(
                Staff.restaurant_id == ctx.restaurant_id,
                Staff.deleted_at.is_(None),
                Staff.is_active.is_(True),
                Role.name == "WAITER",
            )
            .order_by(User.full_name.asc())
        )
    ).all()
    waiter_name_map = {u.id: u.full_name for u, _st in waiter_rows}

    ready_orders = (
        await db.execute(
            select(Order, DiningTable)
            .options(selectinload(Order.items))
            .join(DiningTable, Order.table_id == DiningTable.id)
            .where(
                Order.restaurant_id == ctx.restaurant_id,
                Order.status == "READY",
                or_(DiningTable.assigned_waiter_id == ctx.user_id, DiningTable.assigned_waiter_id.is_(None)),
            )
            .order_by(Order.updated_at.asc())
        )
    ).all()

    open_requests = (
        await db.execute(
            select(ServiceRequest, DiningTable)
            .join(DiningTable, ServiceRequest.table_id == DiningTable.id)
            .where(
                ServiceRequest.restaurant_id == ctx.restaurant_id,
                ServiceRequest.status.in_(["OPEN", "ACKNOWLEDGED"]),
                or_(ServiceRequest.assigned_waiter_id == ctx.user_id, ServiceRequest.assigned_waiter_id.is_(None)),
            )
            .order_by(ServiceRequest.created_at.asc())
        )
    ).all()

    table_ids = [t.id for t in tables]
    session_by_table: dict[uuid.UUID, TableSession] = {}
    cart_by_session: dict[uuid.UUID, SharedCart] = {}
    guests_by_session: dict[uuid.UUID, list[str]] = {}
    orders_by_session: dict[uuid.UUID, list[Order]] = {}

    if table_ids:
        active_sessions = (
            await db.execute(
                select(TableSession)
                .where(
                    TableSession.table_id.in_(table_ids),
                    TableSession.status != "CLOSED",
                )
                .order_by(TableSession.opened_at.desc())
            )
        ).scalars().all()
        for s in active_sessions:
            session_by_table.setdefault(s.table_id, s)

        session_ids = [s.id for s in session_by_table.values()]
        if session_ids:
            active_carts = (
                await db.execute(
                    select(SharedCart)
                    .options(selectinload(SharedCart.items))
                    .where(
                        SharedCart.table_session_id.in_(session_ids),
                        SharedCart.status.in_(["ACTIVE", "UNDER_REVIEW", "CONFIRMED"]),
                        SharedCart.deleted_at.is_(None),
                    )
                    .order_by(SharedCart.created_at.desc())
                )
            ).scalars().all()
            for c in active_carts:
                cart_by_session.setdefault(c.table_session_id, c)

            guest_rows = (
                await db.execute(
                    select(TableSessionGuest.table_session_id, TableSessionGuest.guest_name).where(
                        TableSessionGuest.table_session_id.in_(session_ids)
                    )
                )
            ).all()
            for sid, gname in guest_rows:
                guests_by_session.setdefault(sid, []).append(gname)

            session_orders = (
                await db.execute(
                    select(Order).where(Order.table_session_id.in_(session_ids))
                )
            ).scalars().all()
            for ord_row in session_orders:
                orders_by_session.setdefault(ord_row.table_session_id, []).append(ord_row)

    table_cards = []
    pending_carts_count = 0
    preparing_count = 0
    for t in tables:
        sess = session_by_table.get(t.id)
        cart = cart_by_session.get(sess.id) if sess else None
        cart_data = _serialize_cart(cart)
        has_pending = bool(cart_data and cart_data["item_count"] > 0)
        if has_pending:
            pending_carts_count += 1
        guests = guests_by_session.get(sess.id, []) if sess else []
        active_orders = orders_by_session.get(sess.id, []) if sess else []
        if any(o.status in {"PENDING", "ACCEPTED", "PREPARING"} for o in active_orders):
            preparing_count += 1
        table_cards.append(
            {
                "id": t.id,
                "branch_id": t.branch_id,
                "table_number": t.table_number,
                "zone": t.zone,
                "status": t.status,
                "assigned_waiter_id": t.assigned_waiter_id,
                "assigned_waiter_name": waiter_name_map.get(t.assigned_waiter_id) if t.assigned_waiter_id else None,
                "previous_waiter_name": t.previous_waiter_name,
                "is_locked_by_other": bool(t.assigned_waiter_id and t.assigned_waiter_id != ctx.user_id),
                "session_id": sess.id if sess else None,
                "session_status": sess.status if sess else None,
                "guests": list(guests),
                "pending_cart_items": cart_data["item_count"] if cart_data else 0,
                "pending_cart_total": cart_data["total_amount"] if cart_data else 0.0,
                "order_count": len(active_orders),
            }
        )

    my_served_orders = (
        await db.execute(
            select(Order).where(
                Order.restaurant_id == ctx.restaurant_id,
                Order.waiter_id == ctx.user_id,
                Order.status == "SERVED",
            )
        )
    ).scalars().all()
    my_tables_served = len({o.table_session_id for o in my_served_orders})
    my_total_made = sum((Decimal(o.total_amount) for o in my_served_orders), Decimal("0.00"))

    return {
        "my_stats": {
            "tables_served": my_tables_served,
            "orders_served": len(my_served_orders),
            "total_amount_made": float(my_total_made),
        },
        "kpis": {
            "total_tables": len(tables),
            "occupied_tables": sum(1 for t in tables if t.status != "AVAILABLE"),
            "available_tables": sum(1 for t in tables if t.status == "AVAILABLE"),
            "pending_carts": pending_carts_count,
            "preparing_orders": preparing_count,
            "ready_orders": len(ready_orders),
            "bill_requests": sum(1 for r, _ in open_requests if r.request_type == "BILL_REQUEST"),
        },
        "tables": table_cards,
        "available_waiters": [
            {"id": u.id, "full_name": u.full_name, "staff_code": st.staff_code}
            for u, st in waiter_rows
        ],
        "ready_orders": [
            {
                "id": o.id,
                "order_id": o.id,
                "order_number": o.order_number,
                "table_number": tbl.table_number,
                "round_number": o.round_number,
                "total_amount": float(o.total_amount),
                "items": [{"item_name": it.item_name, "quantity": it.quantity} for it in o.items],
            }
            for o, tbl in ready_orders
        ],
        "service_requests": [
            {
                "id": r.id,
                "table_number": tbl.table_number,
                "request_type": r.request_type,
                "message": r.message,
                "status": r.status,
                "created_at": r.created_at,
            }
            for r, tbl in open_requests
        ],
    }


@router.get("/tables/{table_id}")
async def get_table_detail(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(DiningTable, Restaurant.name, Branch.name, User.full_name)
            .join(Restaurant, Restaurant.id == DiningTable.restaurant_id)
            .join(Branch, Branch.id == DiningTable.branch_id)
            .outerjoin(User, User.id == DiningTable.assigned_waiter_id)
            .where(
                DiningTable.id == table_id,
                DiningTable.restaurant_id == ctx.restaurant_id,
                DiningTable.deleted_at.is_(None),
            )
        )
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    table, restaurant_name, branch_name, assigned_waiter_name = row

    sess = (
        await db.execute(
            select(TableSession)
            .where(TableSession.table_id == table.id, TableSession.status != "CLOSED")
            .order_by(TableSession.opened_at.desc())
        )
    ).scalar_one_or_none()

    cart = None
    guests = []
    orders = []
    if sess:
        cart = (
            await db.execute(
                select(SharedCart)
                .options(selectinload(SharedCart.items))
                .where(
                    SharedCart.table_session_id == sess.id,
                    SharedCart.status.in_(["ACTIVE", "UNDER_REVIEW", "CONFIRMED"]),
                    SharedCart.deleted_at.is_(None),
                )
                .order_by(SharedCart.created_at.desc())
            )
        ).scalar_one_or_none()
        guests = (
            await db.execute(
                select(TableSessionGuest)
                .where(TableSessionGuest.table_session_id == sess.id)
                .order_by(TableSessionGuest.joined_at.asc())
            )
        ).scalars().all()
        orders = (
            await db.execute(
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.table_session_id == sess.id)
                .order_by(Order.round_number.asc(), Order.created_at.asc())
            )
        ).scalars().all()

    return {
        "restaurant_name": restaurant_name,
        "branch_name": branch_name,
        "table": {
            "id": table.id,
            "table_number": table.table_number,
            "zone": table.zone,
            "status": table.status,
            "assigned_waiter_id": table.assigned_waiter_id,
            "assigned_waiter_name": assigned_waiter_name,
            "previous_waiter_name": table.previous_waiter_name,
        },
        "session": {"id": sess.id, "status": sess.status} if sess else None,
        "guests": [
            {"id": g.id, "guest_name": g.guest_name, "whatsapp_number": g.whatsapp_number, "is_host": g.is_host}
            for g in guests
        ],
        "shared_cart": _serialize_cart(cart),
        "orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "round_number": o.round_number,
                "status": o.status,
                "total_amount": float(o.total_amount),
                "items": [{"id": it.id, "item_name": it.item_name, "quantity": it.quantity} for it in o.items],
            }
            for o in orders
        ],
    }


@router.patch("/tables/{table_id}/cart/items/{cart_item_id}")
async def waiter_modify_cart_item(
    table_id: uuid.UUID,
    cart_item_id: uuid.UUID,
    payload: WaiterCartItemPatch,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, cart = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)
    if not sess or not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active cart for table")

    ci = (
        await db.execute(
            select(CartItem).where(
                CartItem.id == cart_item_id,
                CartItem.shared_cart_id == cart.id,
                CartItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not ci:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    if payload.quantity == 0:
        ci.deleted_at = datetime.now(UTC)
        action = "REMOVED"
    else:
        ci.quantity = payload.quantity
        if payload.special_instructions is not None:
            ci.special_instructions = payload.special_instructions
        action = "UPDATED"
    ci.modified_by_waiter = True
    cart.status = "UNDER_REVIEW"

    db.add(
        CartItemEvent(
            restaurant_id=ctx.restaurant_id,
            shared_cart_id=cart.id,
            actor_type="WAITER",
            actor_name=str(ctx.user_id),
            action=action,
            payload_json={"item": ci.item_name, "qty": payload.quantity},
        )
    )
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    serialized = _serialize_cart(cart)
    await hub.broadcast_session(sess.id, "waiter.cart.reviewed", {"cart": serialized})
    return serialized


@router.post("/tables/{table_id}/cart/items", status_code=status.HTTP_201_CREATED)
async def waiter_add_cart_item(
    table_id: uuid.UUID,
    payload: WaiterCartItemAdd,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, cart = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)
    if not sess or not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active session for table")

    menu_item = (
        await db.execute(
            select(MenuItem).where(
                MenuItem.id == payload.menu_item_id,
                MenuItem.restaurant_id == ctx.restaurant_id,
                MenuItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not menu_item or not menu_item.is_available:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Menu item unavailable")

    ci = CartItem(
        restaurant_id=ctx.restaurant_id,
        shared_cart_id=cart.id,
        menu_item_id=menu_item.id,
        item_name=menu_item.name,
        unit_price=Decimal(menu_item.base_price).quantize(Decimal("0.01")),
        quantity=payload.quantity,
        added_by_name="Waiter",
        special_instructions=payload.special_instructions,
        modified_by_waiter=True,
    )
    db.add(ci)
    cart.status = "UNDER_REVIEW"
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    serialized = _serialize_cart(cart)
    await hub.broadcast_session(sess.id, "waiter.cart.reviewed", {"cart": serialized})
    return serialized


@router.post("/tables/{table_id}/submit-order", status_code=status.HTTP_201_CREATED)
async def submit_cart_to_kitchen(
    table_id: uuid.UUID,
    payload: SubmitOrderRequest,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, cart = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)
    if not sess or not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active cart to submit")

    existing_order = (
        await db.execute(
            select(Order).where(
                Order.restaurant_id == ctx.restaurant_id,
                Order.idempotency_key == payload.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing_order:
        return {"order_id": existing_order.id, "order_number": existing_order.order_number, "round_number": existing_order.round_number}

    active_items = [i for i in cart.items if i.deleted_at is None]
    if not active_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Shared cart is empty")

    subtotal = sum((Decimal(i.unit_price) * i.quantity for i in active_items), Decimal("0.00")).quantize(Decimal("0.01"))
    tax = (subtotal * GST_RATE).quantize(Decimal("0.01"))
    total = (subtotal + tax).quantize(Decimal("0.01"))

    customer_names = sorted({i.added_by_name for i in active_items if i.added_by_name})
    customer_summary = ", ".join(customer_names)[:255] if customer_names else "Guest"

    order = Order(
        restaurant_id=ctx.restaurant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        table_session_id=sess.id,
        order_number=f"ORD-{uuid.uuid4().hex[:6].upper()}",
        round_number=cart.round_number,
        waiter_id=ctx.user_id,
        customer_summary=customer_summary,
        idempotency_key=payload.idempotency_key,
        status="PENDING",
        subtotal_amount=subtotal,
        tax_amount=tax,
        total_amount=total,
        notes=payload.notes,
        items=[
            OrderItem(
                restaurant_id=ctx.restaurant_id,
                menu_item_id=ci.menu_item_id,
                item_name=ci.item_name,
                variant_name=ci.variant_name,
                modifiers_json=ci.modifiers_json,
                quantity=ci.quantity,
                unit_price=ci.unit_price,
                line_total=(Decimal(ci.unit_price) * ci.quantity).quantize(Decimal("0.01")),
                special_instructions=ci.special_instructions,
            )
            for ci in active_items
        ],
    )
    db.add(order)
    await db.flush()

    db.add(
        OrderRound(
            restaurant_id=ctx.restaurant_id,
            table_session_id=sess.id,
            round_number=cart.round_number,
            order_id=order.id,
            submitted_by_waiter_id=ctx.user_id,
            status="SUBMITTED",
        )
    )
    db.add(
        OrderStatusHistory(
            restaurant_id=ctx.restaurant_id,
            order_id=order.id,
            from_status=None,
            to_status="PENDING",
            changed_by_user_id=ctx.user_id,
        )
    )
    db.add(
        KitchenTicket(
            restaurant_id=ctx.restaurant_id,
            branch_id=table.branch_id,
            order_id=order.id,
            status="PENDING",
        )
    )

    cart.status = "SUBMITTED"
    cart.submitted_order_id = order.id
    sess.status = "ORDER_PENDING"

    # Open a fresh ACTIVE shared cart for the next round
    next_cart = SharedCart(
        restaurant_id=ctx.restaurant_id,
        branch_id=table.branch_id,
        table_session_id=sess.id,
        round_number=cart.round_number + 1,
        status="ACTIVE",
    )
    db.add(next_cart)

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="ORDER_SUBMITTED_TO_KITCHEN",
        resource_type="order",
        resource_id=str(order.id),
        metadata={"round_number": order.round_number, "table_number": table.table_number},
    )
    await db.commit()

    await hub.broadcast_session(
        sess.id,
        "order.submitted",
        {"order_id": str(order.id), "order_number": order.order_number, "round_number": order.round_number},
    )
    await hub.broadcast(
        ctx.restaurant_id,
        table.branch_id,
        "kitchen.ticket.created",
        {"order_id": str(order.id), "order_number": order.order_number, "table_number": table.table_number},
    )
    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "round_number": order.round_number,
        "status": order.status,
        "total_amount": float(order.total_amount),
    }


@router.post("/orders/{order_id}/serve")
async def mark_order_served(
    order_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    order = (
        await db.execute(
            select(Order).where(Order.id == order_id, Order.restaurant_id == ctx.restaurant_id)
        )
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.status != "READY":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only READY orders can be marked SERVED")

    order.status = "SERVED"
    ticket = (
        await db.execute(select(KitchenTicket).where(KitchenTicket.order_id == order.id))
    ).scalar_one_or_none()
    if ticket:
        ticket.status = "SERVED"

    sess = (await db.execute(select(TableSession).where(TableSession.id == order.table_session_id))).scalar_one_or_none()
    if sess and sess.status not in {"BILL_REQUESTED", "CLOSED"}:
        sess.status = "SERVING"

    db.add(
        OrderStatusHistory(
            restaurant_id=ctx.restaurant_id,
            order_id=order.id,
            from_status="READY",
            to_status="SERVED",
            changed_by_user_id=ctx.user_id,
        )
    )
    await db.commit()
    await hub.broadcast_session(
        order.table_session_id,
        "order.served",
        {"order_id": str(order.id), "order_number": order.order_number, "status": "SERVED"},
    )
    await hub.broadcast(
        ctx.restaurant_id,
        order.branch_id,
        "order.status_changed",
        {"order_id": str(order.id), "order_number": order.order_number, "status": "SERVED"},
    )
    return {"order_id": order.id, "status": "SERVED"}


@router.post("/requests/{request_id}/acknowledge")
async def acknowledge_service_request(
    request_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    req = (
        await db.execute(
            select(ServiceRequest).where(
                ServiceRequest.id == request_id,
                ServiceRequest.restaurant_id == ctx.restaurant_id,
            )
        )
    ).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service request not found")

    if req.status == "OPEN":
        req.status = "ACKNOWLEDGED"
        await db.commit()
        await hub.broadcast(
            ctx.restaurant_id,
            req.branch_id,
            "service.acknowledged",
            {"request_id": str(req.id)},
        )
    return {"id": req.id, "status": req.status}


@router.post("/requests/{request_id}/resolve")
async def resolve_service_request(
    request_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    req = (
        await db.execute(
            select(ServiceRequest).where(
                ServiceRequest.id == request_id,
                ServiceRequest.restaurant_id == ctx.restaurant_id,
            )
        )
    ).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service request not found")

    req.status = "RESOLVED"
    req.resolved_by_user_id = ctx.user_id
    req.resolved_at = datetime.now(UTC)
    await db.commit()
    await hub.broadcast(
        ctx.restaurant_id,
        req.branch_id,
        "service.resolved",
        {"request_id": str(req.id)},
    )
    return {"id": req.id, "status": req.status}


class WaiterCollectPaymentRequest(BaseModel):
    method: str = Field(pattern="^(UPI_COUNTER|CASH)$")


async def _get_or_create_session_invoice(db: AsyncSession, restaurant_id: uuid.UUID, sess: TableSession) -> Invoice:
    inv = (await db.execute(select(Invoice).where(Invoice.table_session_id == sess.id))).scalar_one_or_none()
    if inv:
        return inv

    orders = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.table_session_id == sess.id, Order.status != "CANCELLED")
        )
    ).scalars().all()
    if not orders:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No billable orders for this table yet")

    subtotal = sum((Decimal(o.subtotal_amount) for o in orders), Decimal("0.00")).quantize(Decimal("0.01"))
    cgst = (subtotal * Decimal("0.025")).quantize(Decimal("0.01"))
    sgst = (subtotal * Decimal("0.025")).quantize(Decimal("0.01"))
    total = (subtotal + cgst + sgst).quantize(Decimal("0.01"))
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
        restaurant_id=restaurant_id,
        branch_id=sess.branch_id,
        table_session_id=sess.id,
        invoice_number=f"INV-{uuid.uuid4().hex[:8].upper()}",
        subtotal_amount=subtotal,
        discount_amount=Decimal("0.00"),
        cgst_amount=cgst,
        sgst_amount=sgst,
        total_amount=total,
        line_items_json=line_items,
    )
    db.add(inv)
    await db.flush()
    return inv


@router.get("/tables/{table_id}/payment-qr-svg")
async def get_waiter_payment_qr_svg(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, _ = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active session for table")

    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == ctx.restaurant_id))).scalar_one()
    inv = await _get_or_create_session_invoice(db, ctx.restaurant_id, sess)
    await db.commit()

    balance = (Decimal(inv.total_amount) - Decimal(inv.paid_amount)).quantize(Decimal("0.01"))
    upi_uri = f"upi://pay?pa=dineos@upi&pn={restaurant.name}&am={balance}&cu=INR&tn={inv.invoice_number}"
    img = qrcode.make(upi_uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(content=buf.getvalue(), media_type="image/svg+xml")


@router.post("/tables/{table_id}/collect-payment", status_code=status.HTTP_201_CREATED)
async def waiter_collect_payment_and_generate_bill(
    table_id: uuid.UUID,
    payload: WaiterCollectPaymentRequest,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, _ = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active session for table")

    inv = await _get_or_create_session_invoice(db, ctx.restaurant_id, sess)
    balance = (Decimal(inv.total_amount) - Decimal(inv.paid_amount)).quantize(Decimal("0.01"))
    if balance > 0:
        pay = Payment(
            restaurant_id=ctx.restaurant_id,
            branch_id=inv.branch_id,
            invoice_id=inv.id,
            method=payload.method,
            amount=balance,
            status="CAPTURED",
            idempotency_key=f"wpay_{inv.id}_{uuid.uuid4().hex[:8]}",
            recorded_by_user_id=ctx.user_id,
        )
        db.add(pay)
        await db.flush()
        db.add(
            TableSessionPayment(
                restaurant_id=ctx.restaurant_id,
                table_session_id=sess.id,
                payment_id=pay.id,
            )
        )
        inv.paid_amount = inv.total_amount
        inv.payment_status = "PAID"

    now = datetime.now(UTC)
    sess.status = "CLOSED"
    sess.closed_at = now
    table.status = "AVAILABLE"
    table.assigned_waiter_id = None
    table.previous_waiter_name = None

    await db.execute(
        update(ServiceRequest)
        .where(
            ServiceRequest.table_session_id == sess.id,
            ServiceRequest.status.in_(["OPEN", "ACKNOWLEDGED"]),
        )
        .values(status="RESOLVED", resolved_by_user_id=ctx.user_id, resolved_at=now)
    )

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="WAITER_PAYMENT_COLLECTED_AND_BILLED",
        resource_type="invoice",
        resource_id=str(inv.id),
        metadata={"method": payload.method, "amount": str(inv.total_amount)},
    )
    await db.commit()
    await hub.broadcast_session(sess.id, "table.session.closed", {"invoice_number": inv.invoice_number})
    await hub.broadcast(ctx.restaurant_id, table.branch_id, "payment.completed", {"invoice_number": inv.invoice_number})

    meta_row = (
        await db.execute(
            select(Restaurant.name, Branch.name)
            .outerjoin(Branch, Branch.id == table.branch_id)
            .where(Restaurant.id == ctx.restaurant_id)
        )
    ).first()
    restaurant_name = meta_row[0] if meta_row else "DineOS"
    branch_name = meta_row[1] if meta_row else None
    guest_rows = (
        await db.execute(
            select(TableSessionGuest)
            .where(TableSessionGuest.table_session_id == sess.id)
            .order_by(TableSessionGuest.joined_at.asc())
        )
    ).scalars().all()
    primary_guest = next((g for g in guest_rows if g.whatsapp_number), guest_rows[0] if guest_rows else None)

    return {
        "invoice_id": inv.id,
        "invoice_number": inv.invoice_number,
        "restaurant_name": restaurant_name,
        "branch_name": branch_name,
        "table_number": table.table_number,
        "customer_name": primary_guest.guest_name if primary_guest else None,
        "customer_whatsapp": primary_guest.whatsapp_number if primary_guest else None,
        "method": payload.method,
        "subtotal_amount": float(inv.subtotal_amount),
        "cgst_amount": float(inv.cgst_amount),
        "sgst_amount": float(inv.sgst_amount),
        "total_amount": float(inv.total_amount),
        "paid_amount": float(inv.paid_amount),
        "payment_status": inv.payment_status,
        "line_items": inv.line_items_json,
    }


@router.post("/tables/{table_id}/reset")
async def waiter_reset_table(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table, sess, _ = await _get_active_session_and_cart(db, ctx.restaurant_id, table_id)
    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)
    closed_session_id = None
    if sess:
        now = datetime.now(UTC)
        closed_session_id = sess.id
        sess.status = "CLOSED"
        sess.closed_at = now
        await db.execute(
            update(ServiceRequest)
            .where(
                ServiceRequest.table_session_id == sess.id,
                ServiceRequest.status.in_(["OPEN", "ACKNOWLEDGED"]),
            )
            .values(status="RESOLVED", resolved_by_user_id=ctx.user_id, resolved_at=now)
        )
    table.status = "AVAILABLE"
    table.assigned_waiter_id = None
    table.previous_waiter_name = None

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="WAITER_TABLE_RESET",
        resource_type="dining_table",
        resource_id=str(table.id),
        metadata={"table_number": table.table_number, "closed_session_id": str(closed_session_id) if closed_session_id else None},
    )
    await db.commit()
    if closed_session_id:
        await hub.broadcast_session(closed_session_id, "table.session.closed", {"reason": "reset"})
    await hub.broadcast(ctx.restaurant_id, table.branch_id, "table.updated", {"table_id": str(table.id)})
    return {"status": "reset", "table_id": str(table.id), "table_number": table.table_number}


@router.post("/tables/{table_id}/claim")
async def waiter_claim_table(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table = await db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == ctx.restaurant_id,
        )
    )
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)

    table.assigned_waiter_id = ctx.user_id
    table.previous_waiter_name = None

    open_reqs = (
        await db.scalars(
            select(ServiceRequest).where(
                ServiceRequest.table_id == table.id,
                ServiceRequest.restaurant_id == ctx.restaurant_id,
                ServiceRequest.status.in_(["OPEN", "ACKNOWLEDGED"]),
                ServiceRequest.assigned_waiter_id.is_(None),
            )
        )
    ).all()
    for req in open_reqs:
        req.assigned_waiter_id = ctx.user_id

    waiter_user = await db.scalar(select(User).where(User.id == ctx.user_id))
    waiter_name = waiter_user.full_name if waiter_user else "Waiter"

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="WAITER_TABLE_CLAIMED",
        resource_type="dining_table",
        resource_id=str(table.id),
        metadata={"table_number": table.table_number, "waiter_name": waiter_name},
    )
    await db.commit()

    active_sess = await db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.restaurant_id == ctx.restaurant_id,
            TableSession.status == "ACTIVE",
        )
    )
    if active_sess:
        await hub.broadcast_session(
            active_sess.id,
            "table.session.updated",
            {"table_id": str(table.id), "assigned_waiter_name": waiter_name},
        )
    await hub.broadcast(ctx.restaurant_id, table.branch_id, "table.updated", {"table_id": str(table.id)})
    return {
        "status": "claimed",
        "table_id": str(table.id),
        "assigned_waiter_id": str(ctx.user_id),
        "assigned_waiter_name": waiter_name,
    }


@router.post("/tables/{table_id}/transfer")
async def waiter_transfer_table(
    table_id: uuid.UUID,
    payload: TransferTableRequest,
    ctx: TenantContext = Depends(require_permissions("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table = await db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == ctx.restaurant_id,
        )
    )
    if not table:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    if table.assigned_waiter_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Table is not currently locked to any waiter.",
        )
    await _ensure_table_unlocked_or_owned(db, table, ctx.user_id)

    if payload.target_waiter_id == ctx.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Table is already assigned to you.",
        )

    target_waiter = await db.scalar(
        select(User)
        .join(Staff, Staff.user_id == User.id)
        .join(Role, Role.id == Staff.role_id)
        .where(
            User.id == payload.target_waiter_id,
            Staff.restaurant_id == ctx.restaurant_id,
            Staff.is_active == True,  # noqa: E712
            User.is_active == True,  # noqa: E712
            Role.name == "WAITER",
        )
    )
    if not target_waiter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target waiter not found or inactive.",
        )

    current_user = await db.scalar(select(User).where(User.id == ctx.user_id))
    previous_name = current_user.full_name if current_user else "Previous Waiter"

    table.previous_waiter_name = previous_name
    table.assigned_waiter_id = target_waiter.id

    open_reqs = (
        await db.scalars(
            select(ServiceRequest).where(
                ServiceRequest.table_id == table.id,
                ServiceRequest.restaurant_id == ctx.restaurant_id,
                ServiceRequest.status.in_(["OPEN", "ACKNOWLEDGED"]),
            )
        )
    ).all()
    for req in open_reqs:
        req.assigned_waiter_id = target_waiter.id

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="WAITER_TABLE_TRANSFERRED",
        resource_type="dining_table",
        resource_id=str(table.id),
        metadata={
            "table_number": table.table_number,
            "from_waiter_id": str(ctx.user_id),
            "from_waiter_name": previous_name,
            "to_waiter_id": str(target_waiter.id),
            "to_waiter_name": target_waiter.full_name,
        },
    )
    await db.commit()

    active_sess = await db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.restaurant_id == ctx.restaurant_id,
            TableSession.status == "ACTIVE",
        )
    )
    if active_sess:
        await hub.broadcast_session(
            active_sess.id,
            "table.session.updated",
            {
                "table_id": str(table.id),
                "assigned_waiter_name": target_waiter.full_name,
                "previous_waiter_name": previous_name,
            },
        )
    await hub.broadcast(ctx.restaurant_id, table.branch_id, "table.updated", {"table_id": str(table.id)})
    return {
        "status": "transferred",
        "table_id": str(table.id),
        "assigned_waiter_id": str(target_waiter.id),
        "assigned_waiter_name": target_waiter.full_name,
        "previous_waiter_name": previous_name,
    }
