from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.advanced import InventoryItem, StockMovement

router = APIRouter(prefix="/inventory", tags=["Inventory & Stock"])


class InventoryCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    sku: str = Field(min_length=2, max_length=64)
    unit: str = Field(default="kg", max_length=32)
    quantity: Decimal = Field(default=Decimal("0"), ge=0)
    reorder_level: Decimal = Field(default=Decimal("5"), ge=0)


class StockAdjust(BaseModel):
    delta: Decimal
    reason: str = Field(pattern="^(RESTOCK|ORDER_DEDUCTION|WASTAGE|ADJUSTMENT)$")
    notes: str | None = None


@router.get("")
async def list_inventory(
    ctx: TenantContext = Depends(require_permissions("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    items = (
        await db.execute(
            select(InventoryItem)
            .where(InventoryItem.restaurant_id == ctx.restaurant_id, InventoryItem.deleted_at.is_(None))
            .order_by(InventoryItem.name.asc())
        )
    ).scalars().all()
    return [
        {
            "id": i.id,
            "branch_id": i.branch_id,
            "name": i.name,
            "sku": i.sku,
            "unit": i.unit,
            "quantity": float(i.quantity),
            "reorder_level": float(i.reorder_level),
            "low_stock": i.quantity <= i.reorder_level,
        }
        for i in items
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    payload: InventoryCreate,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = InventoryItem(
        restaurant_id=ctx.restaurant_id,
        branch_id=payload.branch_id,
        name=payload.name.strip(),
        sku=payload.sku.strip().upper(),
        unit=payload.unit.strip(),
        quantity=payload.quantity,
        reorder_level=payload.reorder_level,
    )
    db.add(item)
    await db.flush()
    if payload.quantity > 0:
        db.add(
            StockMovement(
                restaurant_id=ctx.restaurant_id,
                inventory_id=item.id,
                delta=payload.quantity,
                reason="RESTOCK",
                notes="Initial stock",
                actor_user_id=ctx.user_id,
            )
        )
    await db.commit()
    return {"id": item.id, "name": item.name, "sku": item.sku, "quantity": float(item.quantity)}


@router.post("/{item_id}/adjust")
async def adjust_stock(
    item_id: uuid.UUID,
    payload: StockAdjust,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(InventoryItem).where(
                InventoryItem.id == item_id,
                InventoryItem.restaurant_id == ctx.restaurant_id,
                InventoryItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    new_qty = Decimal(item.quantity) + payload.delta
    if new_qty < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Stock cannot be negative")

    item.quantity = new_qty
    db.add(
        StockMovement(
            restaurant_id=ctx.restaurant_id,
            inventory_id=item.id,
            delta=payload.delta,
            reason=payload.reason,
            notes=payload.notes,
            actor_user_id=ctx.user_id,
        )
    )
    await db.commit()
    return {"id": item.id, "quantity": float(item.quantity), "low_stock": item.quantity <= item.reorder_level}
