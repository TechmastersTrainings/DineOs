import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.foundation import Branch, Restaurant
from app.models.governance import SupportMessage, SupportTicket
from app.modules.audit.service import record_audit_log
from app.modules.governance.service import next_sequence_code, record_restaurant_activity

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
        "restaurant_code": restaurant.restaurant_code,
        "name": restaurant.name,
        "slug": restaurant.slug,
        "status": restaurant.status,
        "gstin": restaurant.gstin,
        "email": restaurant.email,
        "phone": restaurant.phone,
        "created_at": restaurant.created_at,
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


class SupportTicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    category: str = Field(default="TECHNICAL", max_length=48)
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    message: str = Field(min_length=3, max_length=2000)


@router.get("/support-tickets")
async def list_my_support_tickets(
    ctx: TenantContext = Depends(require_permissions("restaurant:read")),
    db: AsyncSession = Depends(get_db),
):
    tickets = (
        await db.execute(
            select(SupportTicket)
            .where(SupportTicket.restaurant_id == ctx.restaurant_id, SupportTicket.deleted_at.is_(None))
            .order_by(SupportTicket.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": t.id,
            "ticket_code": t.ticket_code,
            "subject": t.subject,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "created_at": t.created_at,
        }
        for t in tickets
    ]


@router.post("/support-tickets", status_code=status.HTTP_201_CREATED)
async def create_support_ticket(
    payload: SupportTicketCreate,
    ctx: TenantContext = Depends(require_permissions("restaurant:read")),
    db: AsyncSession = Depends(get_db),
):
    ticket_code = await next_sequence_code(db, "SUPPORT_TICKET", "TKT", width=6)
    ticket = SupportTicket(
        ticket_code=ticket_code,
        restaurant_id=ctx.restaurant_id,
        created_by_user_id=ctx.user_id,
        subject=payload.subject.strip(),
        category=payload.category,
        priority=payload.priority,
        status="OPEN",
    )
    db.add(ticket)
    await db.flush()
    db.add(
        SupportMessage(
            ticket_id=ticket.id,
            sender_user_id=ctx.user_id,
            sender_name="Restaurant Admin",
            sender_role=ctx.role,
            body=payload.message.strip(),
        )
    )
    await record_restaurant_activity(
        db,
        restaurant_id=ctx.restaurant_id,
        category="SUPPORT",
        severity=payload.priority,
        description=f"Support ticket {ticket_code} opened: {ticket.subject}",
        related_ref=ticket_code,
        resolution_status="OPEN",
    )
    await db.commit()
    return {
        "id": ticket.id,
        "ticket_code": ticket.ticket_code,
        "subject": ticket.subject,
        "status": ticket.status,
    }
