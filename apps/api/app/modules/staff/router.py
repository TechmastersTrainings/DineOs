import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.core.security import hash_password
from app.models.foundation import Role, Staff, User
from app.modules.audit.service import record_audit_log
from app.modules.auth.rbac import ensure_default_roles
from app.modules.governance.service import (
    next_sequence_code,
    record_account_history,
    record_restaurant_activity,
    staff_prefix_for_role,
)

router = APIRouter(prefix="/staff", tags=["Staff & RBAC"])


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = Field(pattern="^(OWNER|ADMIN|MANAGER|WAITER|KITCHEN|CASHIER|ACCOUNTANT)$")
    branch_ids: list[uuid.UUID] = Field(default_factory=list)


class StaffUpdate(BaseModel):
    role_name: str | None = Field(default=None, pattern="^(OWNER|ADMIN|MANAGER|WAITER|KITCHEN|CASHIER|ACCOUNTANT)$")
    branch_ids: list[uuid.UUID] | None = None
    is_active: bool | None = None


@router.get("")
async def list_staff(
    ctx: TenantContext = Depends(require_permissions("staff:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Staff, User, Role)
        .join(User, Staff.user_id == User.id)
        .join(Role, Staff.role_id == Role.id)
        .where(Staff.restaurant_id == ctx.restaurant_id, Staff.deleted_at.is_(None))
        .order_by(Staff.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": staff.id,
            "staff_code": staff.staff_code,
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": role.name,
            "branch_ids": staff.branch_ids,
            "is_active": staff.is_active,
            "last_login_at": staff.last_login_at,
            "created_at": staff.created_at,
        }
        for staff, user, role in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_staff(
    payload: StaffCreate,
    ctx: TenantContext = Depends(require_permissions("staff:write")),
    db: AsyncSession = Depends(get_db),
):
    existing_user = (
        await db.execute(select(User).where(User.email == payload.email.lower()))
    ).scalar_one_or_none()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    role_map = await ensure_default_roles(db)
    role = role_map[payload.role_name]

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()

    prefix = staff_prefix_for_role(role.name)
    staff_code = await next_sequence_code(db, f"STAFF:{ctx.restaurant_id}:{prefix}", prefix, width=4)
    staff = Staff(
        restaurant_id=ctx.restaurant_id,
        user_id=user.id,
        role_id=role.id,
        staff_code=staff_code,
        created_by_user_id=ctx.user_id,
        branch_ids=[str(b) for b in payload.branch_ids],
    )
    db.add(staff)
    await db.flush()

    await record_account_history(
        db,
        restaurant_id=ctx.restaurant_id,
        staff_id=staff.id,
        user_id=user.id,
        actor_user_id=ctx.user_id,
        event_type="CREATED",
        new_value={"staff_code": staff_code, "role": role.name, "is_active": True},
    )
    await record_restaurant_activity(
        db,
        restaurant_id=ctx.restaurant_id,
        category="STAFF",
        description=f"Staff account {staff_code} ({user.full_name} — {role.name}) created.",
        actor_account_ref=staff_code,
        related_ref=str(staff.id),
    )
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="STAFF_CREATED",
        resource_type="staff",
        resource_id=str(staff.id),
        metadata={"role": role.name, "staff_code": staff_code},
    )
    await db.commit()
    return {
        "id": staff.id,
        "staff_code": staff.staff_code,
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": role.name,
        "branch_ids": staff.branch_ids,
        "is_active": staff.is_active,
    }


@router.patch("/{staff_id}")
async def update_staff(
    staff_id: uuid.UUID,
    payload: StaffUpdate,
    ctx: TenantContext = Depends(require_permissions("staff:write")),
    db: AsyncSession = Depends(get_db),
):
    staff = (
        await db.execute(
            select(Staff).where(
                Staff.id == staff_id,
                Staff.restaurant_id == ctx.restaurant_id,
                Staff.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not staff:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found")

    prev_state = {"is_active": staff.is_active, "role_id": str(staff.role_id)}
    if payload.role_name is not None:
        role_map = await ensure_default_roles(db)
        staff.role_id = role_map[payload.role_name].id
    if payload.branch_ids is not None:
        staff.branch_ids = [str(b) for b in payload.branch_ids]
    if payload.is_active is not None:
        staff.is_active = payload.is_active

    event_type = "STATUS_CHANGED"
    if payload.is_active is False:
        event_type = "SUSPENDED"
    elif payload.is_active is True:
        event_type = "REACTIVATED"
    elif payload.role_name is not None:
        event_type = "ROLE_CHANGED"

    await record_account_history(
        db,
        restaurant_id=ctx.restaurant_id,
        staff_id=staff.id,
        user_id=staff.user_id,
        actor_user_id=ctx.user_id,
        event_type=event_type,
        previous_value=prev_state,
        new_value={"is_active": staff.is_active, "role": payload.role_name},
    )
    await record_restaurant_activity(
        db,
        restaurant_id=ctx.restaurant_id,
        category="STAFF",
        description=f"Staff account {staff.staff_code or staff.id} updated ({event_type}).",
        actor_account_ref=staff.staff_code,
        related_ref=str(staff.id),
    )
    await record_audit_log(
        db,
        restaurant_id=ctx.restaurant_id,
        actor_user_id=ctx.user_id,
        action="STAFF_UPDATED",
        resource_type="staff",
        resource_id=str(staff.id),
    )
    await db.commit()
    return {"id": staff.id, "staff_code": staff.staff_code, "is_active": staff.is_active}
