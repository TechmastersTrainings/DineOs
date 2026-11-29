import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.foundation import Branch, Restaurant
from app.modules.audit.service import record_audit_log

router = APIRouter(prefix="/restaurants", tags=["Restaurants & Branches"])


class BranchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    code: str = Field(min_length=2, max_length=32)
    address: str | None = None
    city: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=32)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    address: str | None = None
    city: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None


@router.get("/current")
async def get_current_restaurant(
    ctx: TenantContext = Depends(require_permissions("restaurant:read")),
    db: AsyncSession = Depends(get_db),
):
    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == ctx.restaurant_id))
    ).scalar_one_or_none()
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "slug": restaurant.slug,
        "status": restaurant.status,
        "gstin": restaurant.gstin,
        "email": restaurant.email,
        "phone": restaurant.phone,
    }


@router.get("/branches")
async def list_branches(
    ctx: TenantContext = Depends(require_permissions("branches:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Branch)
            .where(Branch.restaurant_id == ctx.restaurant_id, Branch.deleted_at.is_(None))
            .order_by(Branch.created_at.asc())
        )
    ).scalars().all()
    return [
        {
            "id": b.id,
            "name": b.name,
            "code": b.code,
            "city": b.city,
            "address": b.address,
            "phone": b.phone,
            "timezone": b.timezone,
            "is_active": b.is_active,
        }
        for b in rows
    ]


@router.post("/branches", status_code=status.HTTP_201_CREATED)
async def create_branch(
    payload: BranchCreate,
    ctx: TenantContext = Depends(require_permissions("branches:write")),
    db: AsyncSession = Depends(get_db),
):
    branch = Branch(
        restaurant_id=ctx.restaurant_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        address=payload.address,
        city=payload.city,
        phone=payload.phone,
        timezone=payload.timezone,
    )
    db.add(branch)
    await db.flush()
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="BRANCH_CREATED",
        resource_type="branch",
        resource_id=str(branch.id),
        metadata={"code": branch.code},
    )
    await db.commit()
    return {
        "id": branch.id,
        "name": branch.name,
        "code": branch.code,
        "city": branch.city,
        "is_active": branch.is_active,
    }


@router.patch("/branches/{branch_id}")
async def update_branch(
    branch_id: uuid.UUID,
    payload: BranchUpdate,
    ctx: TenantContext = Depends(require_permissions("branches:write")),
    db: AsyncSession = Depends(get_db),
):
    branch = (
        await db.execute(
            select(Branch).where(
                Branch.id == branch_id,
                Branch.restaurant_id == ctx.restaurant_id,
                Branch.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not branch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(branch, field, val)

    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="BRANCH_UPDATED",
        resource_type="branch",
        resource_id=str(branch.id),
    )
    await db.commit()
    return {"id": branch.id, "name": branch.name, "is_active": branch.is_active}
