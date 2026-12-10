from datetime import UTC, datetime
from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.ordering import ItemVariant, MenuCategory, MenuItem, Modifier

router = APIRouter(prefix="/menu", tags=["Menu Management"])


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    sort_order: int = 0


class VariantInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price_delta: Decimal = Field(default=Decimal("0.00"), ge=0)


class ModifierInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: Decimal = Field(default=Decimal("0.00"), ge=0)


class MenuItemCreate(BaseModel):
    category_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    description: str | None = None
    base_price: Decimal = Field(gt=0)
    dietary_tag: str = Field(default="VEG", pattern="^(VEG|NON_VEG|VEGAN)$")
    is_bestseller: bool = False
    variants: list[VariantInput] = Field(default_factory=list)
    modifiers: list[ModifierInput] = Field(default_factory=list)


class MenuItemToggle(BaseModel):
    is_available: bool


@router.get("/categories")
async def list_categories(
    ctx: TenantContext = Depends(require_permissions("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(MenuCategory)
            .where(MenuCategory.restaurant_id == ctx.restaurant_id, MenuCategory.deleted_at.is_(None))
            .order_by(MenuCategory.sort_order.asc(), MenuCategory.name.asc())
        )
    ).scalars().all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "sort_order": c.sort_order,
            "is_active": c.is_active,
        }
        for c in rows
    ]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    cat = MenuCategory(
        restaurant_id=ctx.restaurant_id,
        name=payload.name.strip(),
        description=payload.description,
        sort_order=payload.sort_order,
    )
    db.add(cat)
    await db.commit()
    return {"id": cat.id, "name": cat.name, "sort_order": cat.sort_order, "is_active": cat.is_active}


@router.get("/items")
async def list_items(
    ctx: TenantContext = Depends(require_permissions("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    items = (
        await db.execute(
            select(MenuItem)
            .options(selectinload(MenuItem.variants), selectinload(MenuItem.modifiers))
            .where(MenuItem.restaurant_id == ctx.restaurant_id, MenuItem.deleted_at.is_(None))
            .order_by(MenuItem.name.asc())
        )
    ).scalars().all()
    return [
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
    ]


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: MenuItemCreate,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    cat = (
        await db.execute(
            select(MenuCategory).where(
                MenuCategory.id == payload.category_id,
                MenuCategory.restaurant_id == ctx.restaurant_id,
                MenuCategory.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    item = MenuItem(
        restaurant_id=ctx.restaurant_id,
        category_id=cat.id,
        name=payload.name.strip(),
        description=payload.description,
        base_price=payload.base_price,
        dietary_tag=payload.dietary_tag,
        is_bestseller=payload.is_bestseller,
    )
    db.add(item)
    await db.flush()

    for v in payload.variants:
        db.add(
            ItemVariant(
                restaurant_id=ctx.restaurant_id,
                item_id=item.id,
                name=v.name.strip(),
                price_delta=v.price_delta,
            )
        )
    for m in payload.modifiers:
        db.add(
            Modifier(
                restaurant_id=ctx.restaurant_id,
                item_id=item.id,
                name=m.name.strip(),
                price=m.price,
            )
        )
    await db.commit()
    return {"id": item.id, "name": item.name, "base_price": float(item.base_price)}


class MenuItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    base_price: Decimal | None = Field(default=None, gt=0)


@router.patch("/items/{item_id}")
async def update_menu_item(
    item_id: uuid.UUID,
    payload: MenuItemUpdate,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(
                MenuItem.id == item_id,
                MenuItem.restaurant_id == ctx.restaurant_id,
                MenuItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")
    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.base_price is not None:
        item.base_price = payload.base_price
    await db.commit()
    return {"id": item.id, "name": item.name, "base_price": float(item.base_price)}


@router.delete("/items/{item_id}")
async def delete_menu_item(
    item_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(
                MenuItem.id == item_id,
                MenuItem.restaurant_id == ctx.restaurant_id,
                MenuItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")
    item.deleted_at = datetime.now(UTC)
    await db.commit()
    return {"status": "deleted", "id": item.id}


@router.patch("/items/{item_id}/availability")
async def toggle_item_availability(
    item_id: uuid.UUID,
    payload: MenuItemToggle,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(
                MenuItem.id == item_id,
                MenuItem.restaurant_id == ctx.restaurant_id,
                MenuItem.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")
    item.is_available = payload.is_available
    await db.commit()
    return {"id": item.id, "is_available": item.is_available}
