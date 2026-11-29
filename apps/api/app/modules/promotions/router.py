from decimal import Decimal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.advanced import Coupon

router = APIRouter(prefix="/promotions", tags=["Promotions & Coupons"])


class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    discount_type: str = Field(pattern="^(PERCENT|FLAT)$")
    discount_value: Decimal = Field(gt=0)
    min_order_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


@router.get("/coupons")
async def list_coupons(
    ctx: TenantContext = Depends(require_permissions("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Coupon)
            .where(Coupon.restaurant_id == ctx.restaurant_id, Coupon.deleted_at.is_(None))
            .order_by(Coupon.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": c.id,
            "code": c.code,
            "discount_type": c.discount_type,
            "discount_value": float(c.discount_value),
            "min_order_amount": float(c.min_order_amount),
            "is_active": c.is_active,
        }
        for c in rows
    ]


@router.post("/coupons", status_code=status.HTTP_201_CREATED)
async def create_coupon(
    payload: CouponCreate,
    ctx: TenantContext = Depends(require_permissions("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    coupon = Coupon(
        restaurant_id=ctx.restaurant_id,
        code=payload.code.strip().upper(),
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        min_order_amount=payload.min_order_amount,
    )
    db.add(coupon)
    await db.commit()
    return {"id": coupon.id, "code": coupon.code, "discount_type": coupon.discount_type}
