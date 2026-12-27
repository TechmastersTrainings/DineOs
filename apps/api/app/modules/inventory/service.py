import uuid
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.auth import User
from app.models.enums import UserRole
from app.models.inventory import Ingredient, RecipeIngredient, StockMovement
from app.models.menu import CustomerOrder, MenuItem
from app.models.notifications import NotificationRecord
from app.models.tenant import Branch
from app.modules.inventory.schemas import (
    Auto86SyncResponse,
    BranchTransferRequest,
    IngredientCreateRequest,
    IngredientResponse,
    InventoryValuationResponse,
    RecipeMappingRequest,
    StockMovementCreateRequest,
)


def _qty(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ensure_inventory_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Inventory management is restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _to_response(ing: Ingredient) -> IngredientResponse:
    return IngredientResponse(
        id=ing.id,
        name=ing.name,
        category=ing.category,
        unit=ing.unit,
        current_stock=ing.current_stock,
        min_stock_level=ing.min_stock_level,
        unit_cost=ing.unit_cost,
        expiry_date=ing.expiry_date,
        is_active=ing.is_active,
        is_low_stock=Decimal(ing.current_stock) <= Decimal(ing.min_stock_level),
    )


def create_ingredient(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: IngredientCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> IngredientResponse:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)

    dup = db.scalar(
        select(Ingredient.id).where(
            Ingredient.branch_id == branch_id,
            Ingredient.name == payload.name.strip(),
        )
    )
    if dup is not None:
        raise AppError(
            message="An ingredient with this name already exists in this branch.",
            status_code=409,
            code="INGREDIENT_EXISTS",
        )

    opening = _qty(Decimal(payload.opening_stock))
    ing = Ingredient(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        name=payload.name.strip(),
        category=payload.category.strip(),
        unit=payload.unit.strip(),
        current_stock=opening,
        min_stock_level=_qty(Decimal(payload.min_stock_level)),
        unit_cost=_money(Decimal(payload.unit_cost)),
        expiry_date=payload.expiry_date,
    )
    db.add(ing)
    db.flush()

    if opening > 0:
        db.add(
            StockMovement(
                restaurant_id=restaurant_id,
                branch_id=branch_id,
                ingredient_id=ing.id,
                movement_type="STOCK_IN",
                quantity_delta=opening,
                balance_after=opening,
                reference_type="opening_stock",
                reason="Initial opening balance",
                created_by_user_id=actor.user.id,
            )
        )

    record_audit_log(
        db,
        action="inventory.ingredient_created",
        resource_type="ingredient",
        resource_id=ing.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"name": ing.name},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(ing)
    return _to_response(ing)


def list_ingredients(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    low_stock_only: bool = False,
) -> list[IngredientResponse]:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    rows = list(
        db.scalars(
            select(Ingredient)
            .where(Ingredient.restaurant_id == restaurant_id, Ingredient.branch_id == branch_id)
            .order_by(Ingredient.name.asc())
        ).all()
    )
    result = [_to_response(r) for r in rows]
    if low_stock_only:
        result = [r for r in result if r.is_low_stock]
    return result


def record_stock_movement(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    payload: StockMovementCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> IngredientResponse:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    ing = db.scalar(
        select(Ingredient).where(
            Ingredient.id == ingredient_id,
            Ingredient.restaurant_id == restaurant_id,
            Ingredient.branch_id == branch_id,
        )
    )
    if ing is None:
        raise AppError(message="Ingredient not found.", status_code=404)

    current = _qty(Decimal(ing.current_stock))
    qty = _qty(Decimal(payload.quantity))

    if payload.movement_type == "PHYSICAL_COUNT":
        delta = _qty(qty - current)
        new_balance = qty
    elif payload.movement_type in {"STOCK_OUT", "WASTAGE"}:
        delta = -qty
        new_balance = _qty(current + delta)
    elif payload.movement_type == "STOCK_IN":
        delta = qty
        new_balance = _qty(current + delta)
    else:  # ADJUSTMENT
        delta = qty
        new_balance = _qty(current + delta)

    if new_balance < 0:
        raise AppError(
            message=f"Insufficient stock. Available: {current} {ing.unit}.",
            status_code=400,
            code="INSUFFICIENT_STOCK",
        )

    ing.current_stock = new_balance
    db.add(
        StockMovement(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            ingredient_id=ing.id,
            movement_type=payload.movement_type,
            quantity_delta=delta,
            balance_after=new_balance,
            reason=payload.reason.strip() if payload.reason else None,
            created_by_user_id=actor.user.id,
        )
    )
    record_audit_log(
        db,
        action=f"inventory.{payload.movement_type.lower()}",
        resource_type="ingredient",
        resource_id=ing.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"delta": str(delta), "balance": str(new_balance)},
        ip_address=ip_address,
    )
    _sync_menu_availability_internal(db, restaurant_id=restaurant_id, branch_id=branch_id)
    db.commit()
    db.refresh(ing)
    return _to_response(ing)


def list_movements(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    ingredient_id: uuid.UUID | None = None,
) -> list[StockMovement]:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    query = (
        select(StockMovement)
        .where(
            StockMovement.restaurant_id == restaurant_id,
            StockMovement.branch_id == branch_id,
        )
        .order_by(StockMovement.created_at.desc())
        .limit(100)
    )
    if ingredient_id is not None:
        query = query.where(StockMovement.ingredient_id == ingredient_id)
    return list(db.scalars(query).all())


def map_recipe_ingredient(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: RecipeMappingRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> RecipeIngredient:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)

    menu_item = db.scalar(
        select(MenuItem).where(
            MenuItem.id == payload.menu_item_id,
            MenuItem.restaurant_id == restaurant_id,
        )
    )
    if menu_item is None:
        raise AppError(message="Menu item not found.", status_code=404)

    ing = db.scalar(
        select(Ingredient).where(
            Ingredient.id == payload.ingredient_id,
            Ingredient.restaurant_id == restaurant_id,
            Ingredient.branch_id == branch_id,
        )
    )
    if ing is None:
        raise AppError(message="Ingredient not found in this branch.", status_code=404)

    existing = db.scalar(
        select(RecipeIngredient).where(
            RecipeIngredient.menu_item_id == menu_item.id,
            RecipeIngredient.ingredient_id == ing.id,
        )
    )
    if existing is not None:
        existing.quantity_per_unit = _qty(Decimal(payload.quantity_per_unit))
        recipe = existing
    else:
        recipe = RecipeIngredient(
            restaurant_id=restaurant_id,
            menu_item_id=menu_item.id,
            ingredient_id=ing.id,
            quantity_per_unit=_qty(Decimal(payload.quantity_per_unit)),
        )
        db.add(recipe)
    db.flush()
    record_audit_log(
        db,
        action="inventory.recipe_mapped",
        resource_type="recipe_ingredient",
        resource_id=recipe.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(recipe)
    return recipe


def deduct_stock_for_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> int:
    """Transactionally deduct mapped recipe ingredients for a completed order."""
    _ensure_inventory_role(actor)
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
        raise AppError(message="Order not found.", status_code=404)

    deductions = 0
    for line in order.items:
        if line.menu_item_id is None:
            continue
        recipes = db.scalars(
            select(RecipeIngredient).where(
                RecipeIngredient.restaurant_id == restaurant_id,
                RecipeIngredient.menu_item_id == line.menu_item_id,
            )
        ).all()
        for recipe in recipes:
            ing = db.get(Ingredient, recipe.ingredient_id)
            if ing is None:
                continue
            consume = _qty(Decimal(recipe.quantity_per_unit) * line.quantity)
            new_balance = _qty(Decimal(ing.current_stock) - consume)
            ing.current_stock = new_balance
            db.add(
                StockMovement(
                    restaurant_id=restaurant_id,
                    branch_id=ing.branch_id,
                    ingredient_id=ing.id,
                    movement_type="ORDER_DEDUCTION",
                    quantity_delta=-consume,
                    balance_after=new_balance,
                    reference_type="order",
                    reference_id=order.order_number,
                    reason=f"Consumed by {order.order_number}",
                    created_by_user_id=actor.user.id,
                )
            )
            deductions += 1

    _sync_menu_availability_internal(db, restaurant_id=restaurant_id, branch_id=branch_id)
    db.commit()
    return deductions


def transfer_stock_between_branches(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    payload: BranchTransferRequest,
    actor: AuthenticatedUser,
) -> IngredientResponse:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    src = db.scalar(
        select(Ingredient).where(
            Ingredient.id == ingredient_id,
            Ingredient.restaurant_id == restaurant_id,
            Ingredient.branch_id == branch_id,
        )
    )
    if src is None:
        raise AppError(message="Source ingredient not found.", status_code=404)

    target_branch = db.scalar(
        select(Branch).where(
            Branch.id == payload.target_branch_id,
            Branch.restaurant_id == restaurant_id,
        )
    )
    if target_branch is None:
        raise AppError(message="Target branch not found.", status_code=404)

    qty = _qty(Decimal(payload.quantity))
    if Decimal(src.current_stock) < qty:
        raise AppError(message="Insufficient stock for branch transfer.", status_code=400)

    src.current_stock = _qty(Decimal(src.current_stock) - qty)
    db.add(
        StockMovement(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            ingredient_id=src.id,
            movement_type="TRANSFER_OUT",
            quantity_delta=-qty,
            balance_after=src.current_stock,
            reference_type="branch_transfer",
            reference_id=str(target_branch.id),
            reason=payload.reason or f"Transferred to {target_branch.code}",
            created_by_user_id=actor.user.id,
        )
    )

    dst = db.scalar(
        select(Ingredient).where(
            Ingredient.branch_id == target_branch.id,
            Ingredient.name == src.name,
        )
    )
    if dst is None:
        dst = Ingredient(
            restaurant_id=restaurant_id,
            branch_id=target_branch.id,
            name=src.name,
            category=src.category,
            unit=src.unit,
            current_stock=qty,
            min_stock_level=src.min_stock_level,
            unit_cost=src.unit_cost,
        )
        db.add(dst)
        db.flush()
    else:
        dst.current_stock = _qty(Decimal(dst.current_stock) + qty)

    db.add(
        StockMovement(
            restaurant_id=restaurant_id,
            branch_id=target_branch.id,
            ingredient_id=dst.id,
            movement_type="TRANSFER_IN",
            quantity_delta=qty,
            balance_after=dst.current_stock,
            reference_type="branch_transfer",
            reference_id=str(branch_id),
            reason=payload.reason or f"Received from branch {branch_id}",
            created_by_user_id=actor.user.id,
        )
    )
    _sync_menu_availability_internal(db, restaurant_id=restaurant_id, branch_id=branch_id)
    _sync_menu_availability_internal(db, restaurant_id=restaurant_id, branch_id=target_branch.id)
    db.commit()
    db.refresh(src)
    return _to_response(src)


def _notify_managers_auto86(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    disabled_items: list[str],
    enabled_items: list[str],
) -> int:
    if not disabled_items and not enabled_items:
        return 0
    recipients = list(
        db.scalars(
            select(User).where(
                User.restaurant_id == restaurant_id,
                User.role.in_((UserRole.OWNER, UserRole.MANAGER)),
                User.is_active.is_(True),
            )
        ).all()
    )
    sent = 0
    for recipient in recipients:
        if disabled_items:
            db.add(
                NotificationRecord(
                    restaurant_id=restaurant_id,
                    recipient_user_id=recipient.id,
                    channel="IN_APP",
                    priority="HIGH",
                    title=f"Auto-86: {len(disabled_items)} dish(es) paused",
                    body=(
                        "Paused on QR menu due to low recipe stock: "
                        + ", ".join(disabled_items[:5])
                        + ("..." if len(disabled_items) > 5 else "")
                    ),
                    delivery_status="DELIVERED",
                )
            )
            sent += 1
        if enabled_items:
            db.add(
                NotificationRecord(
                    restaurant_id=restaurant_id,
                    recipient_user_id=recipient.id,
                    channel="IN_APP",
                    priority="NORMAL",
                    title=f"Back in stock: {len(enabled_items)} dish(es) restored",
                    body=(
                        "Re-enabled on QR menu after restocking: "
                        + ", ".join(enabled_items[:5])
                        + ("..." if len(enabled_items) > 5 else "")
                    ),
                    delivery_status="DELIVERED",
                )
            )
            sent += 1
    return sent


def _sync_menu_availability_internal(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> tuple[list[str], list[str], int]:
    """Check mapped recipe ingredients in a branch and toggle MenuItem availability."""
    branch_ing_ids = list(
        db.scalars(
            select(Ingredient.id).where(
                Ingredient.restaurant_id == restaurant_id,
                Ingredient.branch_id == branch_id,
            )
        ).all()
    )
    if not branch_ing_ids:
        return [], [], 0

    recipes = list(
        db.scalars(
            select(RecipeIngredient).where(
                RecipeIngredient.restaurant_id == restaurant_id,
                RecipeIngredient.ingredient_id.in_(branch_ing_ids),
            )
        ).all()
    )
    if not recipes:
        return [], [], 0

    by_menu_item: dict[uuid.UUID, list[RecipeIngredient]] = {}
    for recipe in recipes:
        by_menu_item.setdefault(recipe.menu_item_id, []).append(recipe)

    ing_map = {
        ing.id: ing
        for ing in db.scalars(select(Ingredient).where(Ingredient.id.in_(branch_ing_ids))).all()
    }

    disabled_items: list[str] = []
    enabled_items: list[str] = []

    for menu_item_id, item_recipes in by_menu_item.items():
        menu_item = db.get(MenuItem, menu_item_id)
        if menu_item is None or menu_item.restaurant_id != restaurant_id:
            continue
        has_enough = all(
            (ing_map.get(r.ingredient_id) is not None)
            and Decimal(ing_map[r.ingredient_id].current_stock) >= Decimal(r.quantity_per_unit)
            for r in item_recipes
        )
        if not has_enough and menu_item.is_available:
            menu_item.is_available = False
            disabled_items.append(menu_item.name)
        elif has_enough and not menu_item.is_available:
            menu_item.is_available = True
            enabled_items.append(menu_item.name)

    sent = _notify_managers_auto86(
        db,
        restaurant_id=restaurant_id,
        disabled_items=disabled_items,
        enabled_items=enabled_items,
    )
    return disabled_items, enabled_items, sent


def sync_menu_availability(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> Auto86SyncResponse:
    """Explicitly sync menu item availability against branch recipe stock."""
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    disabled, enabled, sent = _sync_menu_availability_internal(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
    )
    if disabled or enabled:
        db.commit()
    return Auto86SyncResponse(
        disabled_items=disabled,
        enabled_items=enabled,
        notifications_sent=sent,
    )


def get_inventory_valuation(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> InventoryValuationResponse:
    _ensure_inventory_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    rows = list(
        db.scalars(
            select(Ingredient).where(
                Ingredient.restaurant_id == restaurant_id,
                Ingredient.branch_id == branch_id,
            )
        ).all()
    )
    low_count = sum(1 for r in rows if Decimal(r.current_stock) <= Decimal(r.min_stock_level))
    total_value = _money(
        sum(
            (max(Decimal(r.current_stock), Decimal("0.000")) * Decimal(r.unit_cost) for r in rows),
            Decimal("0.00"),
        )
    )
    return InventoryValuationResponse(
        total_ingredients=len(rows),
        low_stock_count=low_count,
        total_stock_value=total_value,
    )
