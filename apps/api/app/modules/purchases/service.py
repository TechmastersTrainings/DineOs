import secrets
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access, assert_restaurant_access
from app.models.enums import UserRole
from app.models.inventory import Ingredient, StockMovement
from app.models.purchases import PurchaseOrder, PurchaseOrderItem, Supplier
from app.modules.purchases.schemas import (
    PurchaseOrderCreateRequest,
    ReorderSuggestionResponse,
    SupplierCreateRequest,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _qty(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _ensure_purchase_role(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="Suppliers and purchasing are restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _load_po(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
) -> PurchaseOrder:
    po = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == po_id,
            PurchaseOrder.restaurant_id == restaurant_id,
            PurchaseOrder.branch_id == branch_id,
        )
        .options(selectinload(PurchaseOrder.items))
    )
    if po is None:
        raise AppError(message="Purchase order not found.", status_code=404)
    return po


def create_supplier(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    payload: SupplierCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> Supplier:
    _ensure_purchase_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    supplier = Supplier(
        restaurant_id=restaurant_id,
        name=payload.name.strip(),
        contact_person=payload.contact_person.strip() if payload.contact_person else None,
        phone=payload.phone.strip() if payload.phone else None,
        email=str(payload.email).lower() if payload.email else None,
        gstin=payload.gstin.strip().upper() if payload.gstin else None,
        address=payload.address.strip() if payload.address else None,
    )
    db.add(supplier)
    db.flush()
    record_audit_log(
        db,
        action="purchases.supplier_created",
        resource_type="supplier",
        resource_id=supplier.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(supplier)
    return supplier


def list_suppliers(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[Supplier]:
    _ensure_purchase_role(actor)
    assert_restaurant_access(actor, restaurant_id)
    return list(
        db.scalars(
            select(Supplier)
            .where(Supplier.restaurant_id == restaurant_id)
            .order_by(Supplier.name.asc())
        ).all()
    )


def create_purchase_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: PurchaseOrderCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> PurchaseOrder:
    _ensure_purchase_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    supplier = db.scalar(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.restaurant_id == restaurant_id,
        )
    )
    if supplier is None:
        raise AppError(message="Supplier not found.", status_code=404)

    po_number = f"PO-{datetime.now(UTC).strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
    po = PurchaseOrder(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        supplier_id=supplier.id,
        po_number=po_number,
        status="PENDING_APPROVAL",
        payment_status="UNPAID",
        expected_delivery_date=payload.expected_delivery_date,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.user.id,
    )
    db.add(po)
    db.flush()

    total = Decimal("0.00")
    for line in payload.items:
        ing = db.scalar(
            select(Ingredient).where(
                Ingredient.id == line.ingredient_id,
                Ingredient.restaurant_id == restaurant_id,
                Ingredient.branch_id == branch_id,
            )
        )
        if ing is None:
            raise AppError(message="Ingredient not found in this branch.", status_code=404)
        qty = _qty(Decimal(line.quantity_ordered))
        cost = _money(Decimal(line.unit_cost))
        line_total = _money(qty * cost)
        total += line_total
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                ingredient_id=ing.id,
                quantity_ordered=qty,
                quantity_received=Decimal("0.000"),
                unit_cost=cost,
                line_total=line_total,
            )
        )
    po.total_amount = _money(total)
    record_audit_log(
        db,
        action="purchases.po_created",
        resource_type="purchase_order",
        resource_id=po.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"po_number": po_number, "total": str(po.total_amount)},
        ip_address=ip_address,
    )
    db.commit()
    return _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po.id)


def approve_purchase_order(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> PurchaseOrder:
    _ensure_purchase_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    po = _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po_id)
    if po.status != "PENDING_APPROVAL":
        raise AppError(message="Only PENDING_APPROVAL orders can be approved.", status_code=409)
    po.status = "APPROVED"
    po.approved_by_user_id = actor.user.id
    record_audit_log(
        db,
        action="purchases.po_approved",
        resource_type="purchase_order",
        resource_id=po.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po.id)


def receive_purchase_order_grn(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    invoice_number: str | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> PurchaseOrder:
    """Receive goods (GRN), update stock, and append immutable STOCK_IN movements."""
    _ensure_purchase_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    po = _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po_id)
    if po.status != "APPROVED":
        raise AppError(message="Purchase order must be APPROVED before receiving.", status_code=409)

    for line in po.items:
        ing = db.get(Ingredient, line.ingredient_id)
        if ing is None:
            continue
        qty = _qty(Decimal(line.quantity_ordered))
        line.quantity_received = qty
        ing.current_stock = _qty(Decimal(ing.current_stock) + qty)
        ing.unit_cost = _money(Decimal(line.unit_cost))
        db.add(
            StockMovement(
                restaurant_id=restaurant_id,
                branch_id=branch_id,
                ingredient_id=ing.id,
                movement_type="STOCK_IN",
                quantity_delta=qty,
                balance_after=ing.current_stock,
                reference_type="purchase_order",
                reference_id=po.po_number,
                reason=f"GRN received ({po.po_number})",
                created_by_user_id=actor.user.id,
            )
        )

    po.status = "RECEIVED"
    po.received_at = datetime.now(UTC)
    if invoice_number:
        po.invoice_number = invoice_number.strip()
    record_audit_log(
        db,
        action="purchases.grn_received",
        resource_type="purchase_order",
        resource_id=po.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po.id)


def record_supplier_payment(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    amount: Decimal,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> PurchaseOrder:
    _ensure_purchase_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    po = _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po_id)
    amt = _money(Decimal(amount))
    remaining = _money(Decimal(po.total_amount) - Decimal(po.paid_amount))
    if amt > remaining:
        raise AppError(message=f"Payment exceeds remaining due ({remaining}).", status_code=400)
    po.paid_amount = _money(Decimal(po.paid_amount) + amt)
    po.payment_status = "PAID" if po.paid_amount >= po.total_amount else "PARTIAL"
    record_audit_log(
        db,
        action="purchases.payment_recorded",
        resource_type="purchase_order",
        resource_id=po.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"amount": str(amt)},
        ip_address=ip_address,
    )
    db.commit()
    return _load_po(db, restaurant_id=restaurant_id, branch_id=branch_id, po_id=po.id)


def get_low_stock_suggestions(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[ReorderSuggestionResponse]:
    _ensure_purchase_role(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    rows = list(
        db.scalars(
            select(Ingredient).where(
                Ingredient.restaurant_id == restaurant_id,
                Ingredient.branch_id == branch_id,
            )
        ).all()
    )
    suggestions: list[ReorderSuggestionResponse] = []
    for ing in rows:
        cur = Decimal(ing.current_stock)
        min_lvl = Decimal(ing.min_stock_level)
        if cur <= min_lvl:
            target = max(min_lvl * Decimal("2.0"), Decimal("1.000"))
            suggestions.append(
                ReorderSuggestionResponse(
                    ingredient_id=ing.id,
                    ingredient_name=ing.name,
                    unit=ing.unit,
                    current_stock=_qty(cur),
                    min_stock_level=_qty(min_lvl),
                    suggested_quantity=_qty(target - cur),
                )
            )
    return suggestions
