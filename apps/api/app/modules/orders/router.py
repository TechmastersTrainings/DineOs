from datetime import UTC, datetime, timedelta
from decimal import Decimal
import secrets
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db, set_tenant_rls_context
from app.models.billing import Invoice, Payment
from app.models.collaborative import CartItem, CartItemEvent, SharedCart, TableSessionGuest
from app.models.foundation import Branch, Restaurant, User
from app.modules.billing.pdf import render_invoice_pdf
from app.models.operations import KitchenTicket, ServiceRequest
from app.models.platform import Review
from app.models.ordering import (
    DiningTable,
    ItemVariant,
    MenuCategory,
    MenuItem,
    Modifier,
    Order,
    OrderItem,
    OrderStatusHistory,
    TableQRToken,
    TableSession,
)
from app.modules.realtime.hub import hub

router = APIRouter(prefix="/public/qr", tags=["Customer QR Portal"])
GST_RATE = Decimal("0.05")


class CartItemInput(BaseModel):
    menu_item_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    modifier_ids: list[uuid.UUID] = Field(default_factory=list)
    quantity: int = Field(ge=1, le=50)
    special_instructions: str | None = Field(default=None, max_length=250)


class CustomerOrderCreate(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    notes: str | None = Field(default=None, max_length=500)
    items: list[CartItemInput] = Field(min_length=1)


async def _resolve_qr(db: AsyncSession, token: str, mark_occupied: bool = True):
    row = (
        await db.execute(
            select(TableQRToken, DiningTable, Restaurant, Branch)
            .join(DiningTable, DiningTable.id == TableQRToken.table_id)
            .join(Restaurant, Restaurant.id == DiningTable.restaurant_id)
            .join(Branch, Branch.id == DiningTable.branch_id)
            .where(
                TableQRToken.token == token,
                TableQRToken.is_active.is_(True),
            )
        )
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired QR code")

    _qr, table, restaurant, branch = row
    if not table.is_active or table.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table is currently inactive")

    await set_tenant_rls_context(db, table.restaurant_id)

    session = (
        await db.execute(
            select(TableSession)
            .where(
                TableSession.table_id == table.id,
                TableSession.status.notin_(["CLOSED"]),
            )
            .order_by(TableSession.opened_at.desc())
        )
    ).scalars().first()
    now = datetime.now(UTC)
    dirty = False
    if session and session.expires_at:
        exp = session.expires_at if session.expires_at.tzinfo else session.expires_at.replace(tzinfo=UTC)
        if exp < now:
            session.status = "CLOSED"
            session.closed_at = now
            session = None
            dirty = True

    if not session:
        # Lock table row to prevent concurrent first-time scans creating duplicate sessions
        await db.execute(select(DiningTable.id).where(DiningTable.id == table.id).with_for_update())
        session = (
            await db.execute(
                select(TableSession)
                .where(
                    TableSession.table_id == table.id,
                    TableSession.status.notin_(["CLOSED"]),
                )
                .order_by(TableSession.opened_at.desc())
            )
        ).scalars().first()
        if not session:
            session = TableSession(
                restaurant_id=table.restaurant_id,
                branch_id=table.branch_id,
                table_id=table.id,
                status="ACTIVE",
                expires_at=now + timedelta(hours=6),
            )
            db.add(session)
            dirty = True

    if mark_occupied and table.status == "AVAILABLE":
        table.status = "OCCUPIED"
        dirty = True

    if dirty:
        await db.commit()

    return restaurant, branch, table, session


async def _get_or_create_active_cart(
    db: AsyncSession, restaurant_id: uuid.UUID, branch_id: uuid.UUID, session_id: uuid.UUID
) -> SharedCart:
    cart = (
        await db.execute(
            select(SharedCart)
            .options(selectinload(SharedCart.items))
            .where(
                SharedCart.table_session_id == session_id,
                SharedCart.status.in_(["ACTIVE", "UNDER_REVIEW", "CONFIRMED"]),
                SharedCart.deleted_at.is_(None),
            )
            .order_by(SharedCart.created_at.desc())
        )
    ).scalars().first()
    if cart:
        return cart

    max_round = (
        await db.execute(
            select(func.coalesce(func.max(SharedCart.round_number), 0)).where(
                SharedCart.table_session_id == session_id
            )
        )
    ).scalar_one()
    cart = SharedCart(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_session_id=session_id,
        round_number=int(max_round) + 1,
        status="ACTIVE",
    )
    db.add(cart)
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    return cart


def _serialize_shared_cart(cart: SharedCart) -> dict:
    active_items = [i for i in cart.items if i.deleted_at is None]
    subtotal = sum((Decimal(i.unit_price) * i.quantity for i in active_items), Decimal("0.00")).quantize(Decimal("0.01"))
    tax = (subtotal * GST_RATE).quantize(Decimal("0.01"))
    total = (subtotal + tax).quantize(Decimal("0.01"))
    return {
        "id": cart.id,
        "round_number": cart.round_number,
        "status": cart.status,
        "subtotal_amount": float(subtotal),
        "tax_amount": float(tax),
        "total_amount": float(total),
        "item_count": sum(i.quantity for i in active_items),
        "items": [
            {
                "id": i.id,
                "menu_item_id": i.menu_item_id,
                "item_name": i.item_name,
                "variant_name": i.variant_name,
                "modifiers": i.modifiers_json,
                "unit_price": float(i.unit_price),
                "line_total": float((Decimal(i.unit_price) * i.quantity).quantize(Decimal("0.01"))),
                "quantity": i.quantity,
                "added_by_name": i.added_by_name,
                "special_instructions": i.special_instructions,
                "modified_by_waiter": i.modified_by_waiter,
            }
            for i in active_items
        ],
    }


def _serialize_order(o: Order) -> dict:
    return {
        "id": o.id,
        "order_number": o.order_number,
        "round_number": o.round_number,
        "status": o.status,
        "subtotal_amount": float(o.subtotal_amount),
        "tax_amount": float(o.tax_amount),
        "total_amount": float(o.total_amount),
        "notes": o.notes,
        "created_at": o.created_at,
        "items": [
            {
                "id": it.id,
                "menu_item_id": it.menu_item_id,
                "item_name": it.item_name,
                "variant_name": it.variant_name,
                "modifiers": it.modifiers_json,
                "quantity": it.quantity,
                "unit_price": float(it.unit_price),
                "line_total": float(it.line_total),
                "special_instructions": it.special_instructions,
            }
            for it in o.items
        ],
    }


@router.get("/{token}")
async def get_qr_portal_context(
    token: str,
    include_menu: bool = True,
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token, mark_occupied=False)

    categories = []
    items = []
    if include_menu:
        categories = (
            await db.execute(
                select(MenuCategory)
                .where(
                    MenuCategory.restaurant_id == restaurant.id,
                    MenuCategory.is_active.is_(True),
                    MenuCategory.deleted_at.is_(None),
                )
                .order_by(MenuCategory.sort_order.asc(), MenuCategory.name.asc())
            )
        ).scalars().all()

        items = (
            await db.execute(
                select(MenuItem)
                .options(selectinload(MenuItem.variants), selectinload(MenuItem.modifiers))
                .where(MenuItem.restaurant_id == restaurant.id, MenuItem.deleted_at.is_(None))
                .order_by(MenuItem.name.asc())
            )
        ).scalars().all()

    orders = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.table_session_id == session.id)
            .order_by(Order.round_number.asc(), Order.created_at.asc())
        )
    ).scalars().all()

    guests = (
        await db.execute(
            select(TableSessionGuest)
            .where(TableSessionGuest.table_session_id == session.id)
            .order_by(TableSessionGuest.joined_at.asc())
        )
    ).scalars().all()
    cart = await _get_or_create_active_cart(db, restaurant.id, branch.id, session.id)
    open_requests = (
        await db.execute(
            select(ServiceRequest)
            .where(ServiceRequest.table_session_id == session.id, ServiceRequest.status != "RESOLVED")
            .order_by(ServiceRequest.created_at.desc())
        )
    ).scalars().all()
    latest_inv = (
        await db.execute(
            select(Invoice)
            .where(Invoice.table_session_id == session.id)
            .order_by(Invoice.created_at.desc())
        )
    ).scalars().first()
    assigned_waiter = (
        (await db.execute(select(User).where(User.id == table.assigned_waiter_id))).scalar_one_or_none()
        if table.assigned_waiter_id
        else None
    )

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "wifi_ssid": restaurant.settings_json.get("wifi_ssid"),
            "wifi_password": restaurant.settings_json.get("wifi_password"),
            "upi_vpa": restaurant.settings_json.get("upi_vpa"),
        },
        "branch": {"id": branch.id, "name": branch.name},
        "table": {"id": table.id, "table_number": table.table_number, "zone": table.zone},
        "waiter": {
            "id": assigned_waiter.id,
            "name": assigned_waiter.full_name,
            "previous_waiter_name": table.previous_waiter_name,
        }
        if assigned_waiter
        else None,
        "session": {"id": session.id, "status": session.status},
        "guests": [
            {"id": g.id, "guest_name": g.guest_name, "whatsapp_number": g.whatsapp_number, "is_host": g.is_host}
            for g in guests
        ],
        "shared_cart": _serialize_shared_cart(cart),
        "service_requests": [
            {
                "id": sr.id,
                "request_type": sr.request_type,
                "message": sr.message,
                "status": sr.status,
                "created_at": sr.created_at,
            }
            for sr in open_requests
        ],
        "latest_invoice": {
            "id": latest_inv.id,
            "invoice_number": latest_inv.invoice_number,
            "total_amount": float(latest_inv.total_amount),
            "payment_status": latest_inv.payment_status,
        }
        if latest_inv
        else None,
        "categories": [{"id": c.id, "name": c.name} for c in categories],
        "menu_items": [
            {
                "id": i.id,
                "category_id": i.category_id,
                "name": i.name,
                "description": i.description,
                "base_price": float(i.base_price),
                "dietary_tag": i.dietary_tag,
                "is_available": i.is_available,
                "is_bestseller": i.is_bestseller,
                "variants": [{"id": v.id, "name": v.name, "price_delta": float(v.price_delta)} for v in i.variants],
                "modifiers": [{"id": m.id, "name": m.name, "price": float(m.price)} for m in i.modifiers],
            }
            for i in items
        ],
        "orders": [_serialize_order(o) for o in orders],
    }


class JoinSessionRequest(BaseModel):
    guest_name: str | None = Field(default=None, max_length=120)
    whatsapp_number: str | None = Field(default=None, max_length=32)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)
    special_instructions: str | None = Field(default=None, max_length=250)


@router.post("/{token}/join", status_code=status.HTTP_201_CREATED)
async def join_table_session(
    token: str,
    payload: JoinSessionRequest,
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token)
    existing_count = (
        await db.execute(
            select(func.count(TableSessionGuest.id)).where(TableSessionGuest.table_session_id == session.id)
        )
    ).scalar_one()
    clean_name = (payload.guest_name or "").strip() or f"Guest {int(existing_count) + 1}"
    digits = "".join(ch for ch in (payload.whatsapp_number or "") if ch.isdigit())
    clean_whatsapp = digits if digits else None
    guest = TableSessionGuest(
        restaurant_id=restaurant.id,
        table_session_id=session.id,
        guest_name=clean_name,
        whatsapp_number=clean_whatsapp,
        guest_token=f"gst_{secrets.token_urlsafe(24)}",
        is_host=(int(existing_count) == 0),
    )
    db.add(guest)
    await db.commit()
    await hub.broadcast_session(session.id, "table.session.joined", {"guest_name": guest.guest_name})
    await hub.broadcast(
        restaurant.id,
        branch.id,
        "table.session.joined",
        {"table_number": table.table_number, "guest_name": guest.guest_name},
    )
    visit_count = 1
    if clean_whatsapp:
        prior = (
            await db.execute(
                select(func.count(TableSessionGuest.id)).where(
                    TableSessionGuest.restaurant_id == restaurant.id,
                    TableSessionGuest.whatsapp_number == clean_whatsapp,
                )
            )
        ).scalar_one()
        visit_count = max(1, int(prior))

    return {
        "guest_id": guest.id,
        "guest_name": guest.guest_name,
        "whatsapp_number": guest.whatsapp_number,
        "guest_token": guest.guest_token,
        "session_id": session.id,
        "visit_count": visit_count,
    }


@router.get("/{token}/cart")
async def get_shared_cart(token: str, db: AsyncSession = Depends(get_db)):
    restaurant, branch, _table, session = await _resolve_qr(db, token)
    cart = await _get_or_create_active_cart(db, restaurant.id, branch.id, session.id)
    return _serialize_shared_cart(cart)


@router.post("/{token}/cart/items", status_code=status.HTTP_201_CREATED)
async def add_shared_cart_item(
    token: str,
    payload: CartItemInput,
    x_guest_token: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token)
    cart = await _get_or_create_active_cart(db, restaurant.id, branch.id, session.id)

    guest = None
    if x_guest_token:
        guest = (
            await db.execute(
                select(TableSessionGuest).where(
                    TableSessionGuest.table_session_id == session.id,
                    TableSessionGuest.guest_token == x_guest_token,
                )
            )
        ).scalar_one_or_none()
    actor_name = guest.guest_name if guest else "Guest"

    menu_item = (
        await db.execute(
            select(MenuItem).where(
                MenuItem.id == payload.menu_item_id,
                MenuItem.restaurant_id == restaurant.id,
                MenuItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not menu_item or not menu_item.is_available:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Menu item is unavailable")

    unit_price = Decimal(menu_item.base_price)
    variant_name = None
    if payload.variant_id:
        variant = (
            await db.execute(
                select(ItemVariant).where(
                    ItemVariant.id == payload.variant_id,
                    ItemVariant.item_id == menu_item.id,
                )
            )
        ).scalar_one_or_none()
        if not variant:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid variant")
        unit_price += Decimal(variant.price_delta)
        variant_name = variant.name

    mods_data = []
    if payload.modifier_ids:
        mods = (
            await db.execute(
                select(Modifier).where(Modifier.id.in_(payload.modifier_ids), Modifier.item_id == menu_item.id)
            )
        ).scalars().all()
        for m in mods:
            unit_price += Decimal(m.price)
            mods_data.append({"name": m.name, "price": float(m.price)})

    ci = CartItem(
        restaurant_id=restaurant.id,
        shared_cart_id=cart.id,
        menu_item_id=menu_item.id,
        variant_id=payload.variant_id,
        item_name=menu_item.name,
        variant_name=variant_name,
        modifiers_json=mods_data,
        unit_price=unit_price.quantize(Decimal("0.01")),
        quantity=payload.quantity,
        added_by_guest_id=guest.id if guest else None,
        added_by_name=actor_name,
        special_instructions=payload.special_instructions,
    )
    db.add(ci)
    session.status = "ORDERING"
    db.add(
        CartItemEvent(
            restaurant_id=restaurant.id,
            shared_cart_id=cart.id,
            actor_type="GUEST",
            actor_name=actor_name,
            action="ADDED",
            payload_json={"item": menu_item.name, "qty": payload.quantity},
        )
    )
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    serialized = _serialize_shared_cart(cart)
    await hub.broadcast_session(session.id, "cart.item.added", {"actor": actor_name, "cart": serialized})
    await hub.broadcast(
        restaurant.id,
        branch.id,
        "cart.updated",
        {"table_number": table.table_number, "actor": actor_name, "item_count": serialized["item_count"]},
    )
    return serialized


@router.patch("/{token}/cart/items/{cart_item_id}")
async def update_shared_cart_item(
    token: str,
    cart_item_id: uuid.UUID,
    payload: CartItemUpdateRequest,
    x_guest_token: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token)
    cart = await _get_or_create_active_cart(db, restaurant.id, branch.id, session.id)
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

    db.add(
        CartItemEvent(
            restaurant_id=restaurant.id,
            shared_cart_id=cart.id,
            actor_type="GUEST",
            actor_name=ci.added_by_name,
            action=action,
            payload_json={"item": ci.item_name, "qty": payload.quantity},
        )
    )
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    serialized = _serialize_shared_cart(cart)
    await hub.broadcast_session(session.id, f"cart.item.{action.lower()}", {"cart": serialized})
    await hub.broadcast(
        restaurant.id,
        branch.id,
        "cart.updated",
        {"table_number": table.table_number, "item_count": serialized["item_count"]},
    )
    return serialized


@router.delete("/{token}/cart/items/{cart_item_id}")
async def remove_shared_cart_item(
    token: str,
    cart_item_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    return await update_shared_cart_item(
        token=token,
        cart_item_id=cart_item_id,
        payload=CartItemUpdateRequest(quantity=0),
        db=db,
    )


@router.post("/{token}/orders", status_code=status.HTTP_201_CREATED)
async def place_customer_order(
    token: str,
    payload: CustomerOrderCreate,
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token)

    existing_order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(
                Order.restaurant_id == restaurant.id,
                Order.idempotency_key == payload.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing_order:
        return _serialize_order(existing_order)

    subtotal = Decimal("0.00")
    order_items: list[OrderItem] = []

    item_ids = list({line.menu_item_id for line in payload.items})
    variant_ids = list({line.variant_id for line in payload.items if line.variant_id})
    modifier_ids = list({mid for line in payload.items for mid in line.modifier_ids})

    menu_items_by_id: dict[uuid.UUID, MenuItem] = {}
    if item_ids:
        menu_rows = (
            await db.execute(
                select(MenuItem).where(
                    MenuItem.id.in_(item_ids),
                    MenuItem.restaurant_id == restaurant.id,
                    MenuItem.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        menu_items_by_id = {m.id: m for m in menu_rows}

    variants_by_id: dict[uuid.UUID, ItemVariant] = {}
    if variant_ids:
        variant_rows = (
            await db.execute(select(ItemVariant).where(ItemVariant.id.in_(variant_ids)))
        ).scalars().all()
        variants_by_id = {v.id: v for v in variant_rows}

    mods_by_id: dict[uuid.UUID, Modifier] = {}
    if modifier_ids:
        mod_rows = (
            await db.execute(select(Modifier).where(Modifier.id.in_(modifier_ids)))
        ).scalars().all()
        mods_by_id = {m.id: m for m in mod_rows}

    for line in payload.items:
        menu_item = menu_items_by_id.get(line.menu_item_id)
        if not menu_item or not menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more selected menu items are unavailable",
            )

        unit_price = Decimal(menu_item.base_price)
        variant_name = None
        if line.variant_id:
            variant = variants_by_id.get(line.variant_id)
            if not variant or variant.item_id != menu_item.id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid item variant")
            unit_price += Decimal(variant.price_delta)
            variant_name = variant.name

        mods_data = []
        for mid in line.modifier_ids:
            mod = mods_by_id.get(mid)
            if mod and mod.item_id == menu_item.id:
                unit_price += Decimal(mod.price)
                mods_data.append({"name": mod.name, "price": float(mod.price)})

        line_total = (unit_price * line.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        order_items.append(
            OrderItem(
                restaurant_id=restaurant.id,
                menu_item_id=menu_item.id,
                item_name=menu_item.name,
                variant_name=variant_name,
                modifiers_json=mods_data,
                quantity=line.quantity,
                unit_price=unit_price.quantize(Decimal("0.01")),
                line_total=line_total,
                special_instructions=line.special_instructions,
            )
        )

    tax_amount = (subtotal * GST_RATE).quantize(Decimal("0.01"))
    total_amount = (subtotal + tax_amount).quantize(Decimal("0.01"))

    order = Order(
        restaurant_id=restaurant.id,
        branch_id=branch.id,
        table_id=table.id,
        table_session_id=session.id,
        order_number=f"ORD-{uuid.uuid4().hex[:6].upper()}",
        idempotency_key=payload.idempotency_key,
        status="PENDING",
        subtotal_amount=subtotal,
        tax_amount=tax_amount,
        total_amount=total_amount,
        notes=payload.notes,
        items=order_items,
    )
    db.add(order)
    await db.flush()

    db.add(
        OrderStatusHistory(
            restaurant_id=restaurant.id,
            order_id=order.id,
            from_status=None,
            to_status="PENDING",
        )
    )
    db.add(
        KitchenTicket(
            restaurant_id=restaurant.id,
            branch_id=branch.id,
            order_id=order.id,
            status="PENDING",
        )
    )
    await db.commit()
    await db.refresh(order, attribute_names=["items"])
    serialized = _serialize_order(order)
    await hub.broadcast(
        restaurant.id,
        branch.id,
        "order.created",
        {"order_id": str(order.id), "order_number": order.order_number, "table_number": table.table_number},
    )
    return serialized


class ServiceRequestCreate(BaseModel):
    request_type: str = Field(pattern="^(WAITER_CALL|BILL_REQUEST|WATER_CUTLERY)$")
    message: str | None = Field(default=None, max_length=250)


@router.post("/{token}/service-requests", status_code=status.HTTP_201_CREATED)
async def create_service_request(
    token: str,
    payload: ServiceRequestCreate,
    db: AsyncSession = Depends(get_db),
):
    restaurant, branch, table, session = await _resolve_qr(db, token)
    req = ServiceRequest(
        restaurant_id=restaurant.id,
        branch_id=branch.id,
        table_id=table.id,
        table_session_id=session.id,
        request_type=payload.request_type,
        message=payload.message,
        status="OPEN",
        assigned_waiter_id=table.assigned_waiter_id,
    )
    if payload.request_type == "BILL_REQUEST":
        session.status = "BILL_REQUESTED"
        table.status = "BILL_REQUESTED"

    db.add(req)
    await db.commit()
    await hub.broadcast(
        restaurant.id,
        branch.id,
        "service.requested",
        {
            "request_id": str(req.id),
            "table_number": table.table_number,
            "request_type": req.request_type,
        },
    )
    return {
        "id": req.id,
        "request_type": req.request_type,
        "message": req.message,
        "status": req.status,
        "created_at": req.created_at,
    }


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


@router.post("/{token}/reviews", status_code=status.HTTP_201_CREATED)
async def submit_customer_review(
    token: str,
    payload: ReviewCreate,
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(TableQRToken, DiningTable, Restaurant)
            .join(DiningTable, DiningTable.id == TableQRToken.table_id)
            .join(Restaurant, Restaurant.id == DiningTable.restaurant_id)
            .where(TableQRToken.token == token, TableQRToken.is_active.is_(True))
        )
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired QR code")

    _qr, table, restaurant = row
    await set_tenant_rls_context(db, restaurant.id)
    latest_session = (
        await db.execute(
            select(TableSession)
            .where(TableSession.table_id == table.id)
            .order_by(TableSession.opened_at.desc())
        )
    ).scalars().first()
    if not latest_session:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No dining session found to review")

    rv = Review(
        restaurant_id=restaurant.id,
        table_session_id=latest_session.id,
        rating=payload.rating,
        comment=payload.comment,
    )
    db.add(rv)
    await db.commit()
    return {"id": rv.id, "rating": rv.rating, "comment": rv.comment}


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice_pdf(invoice_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    inv = (await db.execute(select(Invoice).where(Invoice.id == invoice_id))).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == inv.restaurant_id))).scalar_one()
    branch = (await db.execute(select(Branch).where(Branch.id == inv.branch_id))).scalar_one_or_none()
    sess = (await db.execute(select(TableSession).where(TableSession.id == inv.table_session_id))).scalar_one_or_none()
    table = (
        (await db.execute(select(DiningTable).where(DiningTable.id == sess.table_id))).scalar_one_or_none()
        if sess
        else None
    )
    guest_rows = (
        (
            await db.execute(
                select(TableSessionGuest)
                .where(TableSessionGuest.table_session_id == inv.table_session_id)
                .order_by(TableSessionGuest.joined_at.asc())
            )
        ).scalars().all()
    )
    primary_guest = next((g for g in guest_rows if g.whatsapp_number), guest_rows[0] if guest_rows else None)
    payment = (
        await db.execute(
            select(Payment)
            .where(Payment.invoice_id == inv.id, Payment.status == "CAPTURED")
            .order_by(Payment.created_at.desc())
        )
    ).scalars().first()

    pdf_bytes = render_invoice_pdf(
        hotel_name=restaurant.name,
        branch_name=branch.name if branch else None,
        gstin=restaurant.gstin,
        invoice_number=inv.invoice_number,
        table_number=table.table_number if table else "-",
        payment_method=payment.method if payment else inv.payment_status,
        customer_name=primary_guest.guest_name if primary_guest else None,
        customer_whatsapp=primary_guest.whatsapp_number if primary_guest else None,
        created_at=inv.created_at,
        line_items=inv.line_items_json or [],
        subtotal_amount=float(inv.subtotal_amount),
        cgst_amount=float(inv.cgst_amount),
        sgst_amount=float(inv.sgst_amount),
        total_amount=float(inv.total_amount),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{restaurant.name.replace(" ", "_")}-{inv.invoice_number}.pdf"'},
    )
