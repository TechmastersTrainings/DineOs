from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, get_current_tenant
from app.models.foundation import AuditLog, Branch, Restaurant
from app.models.platform import Subscription, SubscriptionPlan
from app.modules.audit.service import record_audit_log

router = APIRouter(prefix="/admin", tags=["Platform Super Admin"])


def require_super_admin(ctx: TenantContext = Depends(get_current_tenant)) -> TenantContext:
    if not ctx.is_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super Admin access required")
    return ctx


class PlanCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    monthly_price: Decimal = Field(ge=0)
    max_branches: int = Field(default=1, ge=1)
    max_tables: int = Field(default=20, ge=1)


class RestaurantStatusUpdate(BaseModel):
    status: str = Field(pattern="^(TRIAL|ACTIVE|SUSPENDED)$")


@router.get("/overview")
async def get_platform_overview(
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    restaurants = (await db.execute(select(Restaurant).order_by(Restaurant.created_at.desc()))).scalars().all()
    plans = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.monthly_price.asc()))).scalars().all()
    subs = (await db.execute(select(Subscription))).scalars().all()
    plan_map = {p.id: p for p in plans}

    mrr = sum(
        (Decimal(plan_map[s.plan_id].monthly_price) for s in subs if s.status == "ACTIVE" and s.plan_id in plan_map),
        Decimal("0.00"),
    )

    branch_counts = dict(
        (await db.execute(select(Branch.restaurant_id, func.count(Branch.id)).group_by(Branch.restaurant_id))).all()
    )

    audit_rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(25))
    ).scalars().all()

    return {
        "total_restaurants": len(restaurants),
        "active_restaurants": sum(1 for r in restaurants if r.status == "ACTIVE"),
        "platform_mrr": float(mrr),
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "slug": r.slug,
                "email": r.email,
                "status": r.status,
                "branch_count": int(branch_counts.get(r.id, 0)),
                "created_at": r.created_at,
            }
            for r in restaurants
        ],
        "plans": [
            {
                "id": p.id,
                "name": p.name,
                "monthly_price": float(p.monthly_price),
                "max_branches": p.max_branches,
                "max_tables": p.max_tables,
            }
            for p in plans
        ],
        "audit_logs": [
            {
                "id": a.id,
                "restaurant_id": a.restaurant_id,
                "action": a.action,
                "resource_type": a.resource_type,
                "created_at": a.created_at,
            }
            for a in audit_rows
        ],
    }


@router.patch("/restaurants/{restaurant_id}/status")
async def update_restaurant_status(
    restaurant_id: uuid.UUID,
    payload: RestaurantStatusUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))).scalar_one_or_none()
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    restaurant.status = payload.status
    await record_audit_log(
        db,
        restaurant_id=restaurant.id,
        actor_user_id=ctx.user_id,
        action=f"PLATFORM_RESTAURANT_{payload.status}",
        resource_type="restaurant",
        resource_id=str(restaurant.id),
    )
    await db.commit()
    return {"id": restaurant.id, "status": restaurant.status}


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def create_plan(
    payload: PlanCreate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = SubscriptionPlan(
        name=payload.name.strip(),
        monthly_price=payload.monthly_price,
        max_branches=payload.max_branches,
        max_tables=payload.max_tables,
    )
    db.add(plan)
    await record_audit_log(
        db,
        restaurant_id=None,
        actor_user_id=ctx.user_id,
        action="SUBSCRIPTION_PLAN_CREATED",
        resource_type="subscription_plan",
        metadata={"name": plan.name},
    )
    await db.commit()
    return {"id": plan.id, "name": plan.name, "monthly_price": float(plan.monthly_price)}
