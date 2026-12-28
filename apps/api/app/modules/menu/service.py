import json
import secrets
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.models.auth import User
from app.models.enums import OrderStatus, ServiceRequestType, TableStatus, UserRole
from app.models.menu import (
    CustomerFeedback,
    CustomerOrder,
    CustomerOrderItem,
    MenuCategory,
    MenuItem,
    MenuItemAddon,
    MenuItemVariant,
    ServiceRequest,
)
from app.models.tables import DiningTable, TableSession
from app.models.tenant import Branch, Restaurant
from app.modules.menu.schemas import (
    CategoryCreateRequest,
    FeedbackCreateRequest,
    MenuItemCreateRequest,
    MenuItemUpdateRequest,
    OrderItemSummary,
    PublicMenuResponse,
    QrOrderCreateRequest,
    QrOrderResponse,
    ServiceRequestCreate,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _resolve_qr_table(db: Session, qr_token: str) -> tuple[DiningTable, Restaurant, Branch]:
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.qr_token == qr_token,
            DiningTable.is_active.is_(True),
        )
    )
    if table is None:
        raise AppError(
            message="This QR code is invalid or no longer active.",
            status_code=404,
            code="QR_NOT_FOUND",
        )
    restaurant = db.get(Restaurant, table.restaurant_id)
    branch = db.get(Branch, table.branch_id)
    if restaurant is None or branch is None or not restaurant.is_active or not branch.is_active:
        raise AppError(
            message="This restaurant branch is currently unavailable.",
            status_code=404,
            code="RESTAURANT_UNAVAILABLE",
        )
    return table, restaurant, branch


def _ensure_active_session(db: Session, table: DiningTable) -> TableSession:
    session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    if session is not None:
        if table.status in {TableStatus.AVAILABLE, TableStatus.CLEANING, TableStatus.RESERVED}:
            table.status = TableStatus.OCCUPIED
        return session
    session = TableSession(
        restaurant_id=table.restaurant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        session_token=secrets.token_urlsafe(32),
        guest_count=1,
        status="ACTIVE",
        opened_by_user_id=None,
    )
    db.add(session)
    table.status = TableStatus.OCCUPIED
    db.flush()
    return session


def _order_to_response(order: CustomerOrder) -> QrOrderResponse:
    return QrOrderResponse(
        order_number=order.order_number,
        status=order.status,
        subtotal_amount=order.subtotal_amount,
        tax_amount=order.tax_amount,
        total_amount=order.total_amount,
        created_at=order.created_at,
        items=[
            OrderItemSummary(
                item_name=row.item_name_snapshot,
                variant_name=row.variant_name_snapshot,
                quantity=row.quantity,
                unit_price=row.unit_price,
                line_total=row.line_total,
            )
            for row in order.items
        ],
    )


# --- Staff Menu CRUD ---


def create_category(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: CategoryCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> MenuCategory:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    assert_restaurant_access(actor, restaurant_id)

    category = MenuCategory(
        restaurant_id=restaurant_id,
        parent_category_id=payload.parent_category_id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        sort_order=payload.sort_order,
    )
    db.add(category)
    db.flush()
    record_audit_log(
        db,
        action="menu.category_created",
        resource_type="menu_category",
        resource_id=category.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(category)
    return category


def list_categories(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[MenuCategory]:
    assert_restaurant_access(actor, restaurant_id)
    return list(
        db.scalars(
            select(MenuCategory)
            .where(MenuCategory.restaurant_id == restaurant_id)
            .order_by(MenuCategory.sort_order.asc(), MenuCategory.name.asc())
        ).all()
    )


def create_menu_item(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: MenuItemCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> MenuItem:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    assert_restaurant_access(actor, restaurant_id)

    category = db.scalar(
        select(MenuCategory).where(
            MenuCategory.id == payload.category_id,
            MenuCategory.restaurant_id == restaurant_id,
        )
    )
    if category is None:
        raise AppError(
            message="Menu category not found.", status_code=404, code="CATEGORY_NOT_FOUND"
        )

    item = MenuItem(
        restaurant_id=restaurant_id,
        category_id=category.id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        base_price=_money(payload.base_price),
        dietary_type=payload.dietary_type,
        is_combo=payload.is_combo,
        is_available=payload.is_available,
        available_from=payload.available_from,
        available_until=payload.available_until,
        sort_order=payload.sort_order,
    )
    db.add(item)
    db.flush()

    for var in payload.variants:
        db.add(
            MenuItemVariant(
                menu_item_id=item.id,
                name=var.name.strip(),
                price_delta=_money(var.price_delta),
                is_default=var.is_default,
            )
        )
    for addon in payload.addons:
        db.add(
            MenuItemAddon(
                menu_item_id=item.id,
                name=addon.name.strip(),
                price=_money(addon.price),
            )
        )

    record_audit_log(
        db,
        action="menu.item_created",
        resource_type="menu_item",
        resource_id=item.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"name": item.name},
        ip_address=ip_address,
    )
    db.commit()
    return db.scalars(
        select(MenuItem)
        .where(MenuItem.id == item.id)
        .options(selectinload(MenuItem.variants), selectinload(MenuItem.addons))
    ).one()


def list_menu_items(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[MenuItem]:
    assert_restaurant_access(actor, restaurant_id)
    return list(
        db.scalars(
            select(MenuItem)
            .where(MenuItem.restaurant_id == restaurant_id)
            .options(selectinload(MenuItem.variants), selectinload(MenuItem.addons))
            .order_by(MenuItem.sort_order.asc(), MenuItem.name.asc())
        ).all()
    )


def update_menu_item(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: MenuItemUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> MenuItem:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    assert_restaurant_access(actor, restaurant_id)

    item = db.scalar(
        select(MenuItem)
        .where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant_id)
        .options(selectinload(MenuItem.variants), selectinload(MenuItem.addons))
    )
    if item is None:
        raise AppError(message="Menu item not found.", status_code=404, code="ITEM_NOT_FOUND")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "base_price" and value is not None:
            value = _money(value)
        if isinstance(value, str):
            value = value.strip()
        setattr(item, field, value)

    record_audit_log(
        db,
        action="menu.item_updated",
        resource_type="menu_item",
        resource_id=item.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(item)
    return item


# --- Public Customer QR Menu & Ordering ---


def get_public_menu(db: Session, *, qr_token: str) -> PublicMenuResponse:
    table, restaurant, branch = _resolve_qr_table(db, qr_token)
    categories = list(
        db.scalars(
            select(MenuCategory)
            .where(MenuCategory.restaurant_id == restaurant.id, MenuCategory.is_active.is_(True))
            .order_by(MenuCategory.sort_order.asc(), MenuCategory.name.asc())
        ).all()
    )
    items = list(
        db.scalars(
            select(MenuItem)
            .where(MenuItem.restaurant_id == restaurant.id, MenuItem.is_available.is_(True))
            .options(selectinload(MenuItem.variants), selectinload(MenuItem.addons))
            .order_by(MenuItem.sort_order.asc(), MenuItem.name.asc())
        ).all()
    )
    waiter_name: str | None = None
    if table.assigned_waiter_id is not None:
        waiter = db.get(User, table.assigned_waiter_id)
        if waiter is not None:
            waiter_name = waiter.full_name

    active_session = db.scalar(
        select(TableSession)
        .where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
        .order_by(TableSession.opened_at.desc())
    )

    return PublicMenuResponse(
        restaurant_name=restaurant.name,
        branch_name=branch.name,
        table_number=table.table_number,
        assigned_waiter_name=waiter_name,
        active_session_token=active_session.session_token if active_session else None,
        currency_code=branch.currency_override or restaurant.currency_code,
        accepts_qr_ordering=restaurant.accepts_qr_ordering,
        categories=categories,
        items=items,
    )


def place_public_qr_order(
    db: Session,
    *,
    qr_token: str,
    payload: QrOrderCreateRequest,
) -> QrOrderResponse:
    table, restaurant, _branch = _resolve_qr_table(db, qr_token)
    if not restaurant.accepts_qr_ordering:
        raise AppError(
            message="QR ordering is currently disabled.",
            status_code=403,
            code="QR_ORDERING_DISABLED",
        )

    if payload.idempotency_key:
        existing = db.scalar(
            select(CustomerOrder)
            .where(
                CustomerOrder.restaurant_id == restaurant.id,
                CustomerOrder.idempotency_key == payload.idempotency_key,
            )
            .options(selectinload(CustomerOrder.items))
        )
        if existing is not None:
            return _order_to_response(existing)

    session = _ensure_active_session(db, table)
    order_number = (
        f"{restaurant.order_number_prefix}-{datetime.now(UTC).strftime('%y%m%d')}-"
        f"{secrets.token_hex(3).upper()}"
    )

    order = CustomerOrder(
        restaurant_id=restaurant.id,
        branch_id=table.branch_id,
        table_id=table.id,
        table_session_id=session.id,
        order_number=order_number,
        idempotency_key=payload.idempotency_key,
        status=OrderStatus.ACCEPTED if restaurant.auto_accept_orders else OrderStatus.PENDING,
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
                MenuItem.restaurant_id == restaurant.id,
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
            if variant is None or not variant.is_available:
                raise AppError(
                    message="Selected variant is unavailable.",
                    status_code=400,
                    code="VARIANT_UNAVAILABLE",
                )
            unit_price += Decimal(variant.price_delta)
            variant_name = variant.name

        selected_addons = []
        if line.addon_ids:
            addon_map = {a.id: a for a in menu_item.addons if a.is_available}
            for aid in line.addon_ids:
                addon = addon_map.get(aid)
                if addon is None:
                    raise AppError(
                        message="Selected add-on is unavailable.",
                        status_code=400,
                        code="ADDON_UNAVAILABLE",
                    )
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

    db.commit()
    loaded = db.scalars(
        select(CustomerOrder)
        .where(CustomerOrder.id == order.id)
        .options(selectinload(CustomerOrder.items))
    ).one()
    return _order_to_response(loaded)


def list_public_qr_orders(db: Session, *, qr_token: str) -> list[QrOrderResponse]:
    table, _restaurant, _branch = _resolve_qr_table(db, qr_token)
    session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    if session is None:
        return []
    orders = db.scalars(
        select(CustomerOrder)
        .where(
            CustomerOrder.table_session_id == session.id,
            CustomerOrder.status.notin_([OrderStatus.COMPLETED, OrderStatus.CANCELLED]),
        )
        .options(selectinload(CustomerOrder.items))
        .order_by(CustomerOrder.created_at.desc())
    ).all()
    return [_order_to_response(order) for order in orders]


def create_service_request(
    db: Session,
    *,
    qr_token: str,
    payload: ServiceRequestCreate,
) -> ServiceRequest:
    table, _restaurant, _branch = _resolve_qr_table(db, qr_token)
    session = _ensure_active_session(db, table)
    req = ServiceRequest(
        restaurant_id=table.restaurant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        table_session_id=session.id,
        request_type=payload.request_type,
        status="OPEN",
        note=payload.note.strip() if payload.note else None,
    )
    db.add(req)
    if payload.request_type == ServiceRequestType.BILL:
        table.status = TableStatus.BILL_REQUESTED
    db.commit()
    db.refresh(req)
    return req


def submit_customer_feedback(
    db: Session,
    *,
    qr_token: str,
    payload: FeedbackCreateRequest,
) -> CustomerFeedback:
    table, _restaurant, _branch = _resolve_qr_table(db, qr_token)
    session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    fb = CustomerFeedback(
        restaurant_id=table.restaurant_id,
        branch_id=table.branch_id,
        table_session_id=session.id if session else None,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb
