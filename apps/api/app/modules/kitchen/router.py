from datetime import UTC, datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import TenantContext, require_permissions
from app.models.foundation import User
from app.models.operations import KitchenStation, KitchenTicket
from app.models.ordering import DiningTable, Order, OrderStatusHistory
from app.modules.realtime.hub import hub

router = APIRouter(prefix="/kds", tags=["Kitchen Display System"])

VALID_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY", "CANCELLED"},
    "READY": {"SERVED"},
}


class StationCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=2, max_length=80)


class TicketTransition(BaseModel):
    to_status: str = Field(pattern="^(ACCEPTED|PREPARING|READY|CANCELLED)$")


@router.get("/stations")
async def list_stations(
    ctx: TenantContext = Depends(require_permissions("kds:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(KitchenStation).where(
                KitchenStation.restaurant_id == ctx.restaurant_id,
                KitchenStation.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    return [{"id": s.id, "branch_id": s.branch_id, "name": s.name, "is_active": s.is_active} for s in rows]


@router.post("/stations", status_code=status.HTTP_201_CREATED)
async def create_station(
    payload: StationCreate,
    ctx: TenantContext = Depends(require_permissions("kds:write")),
    db: AsyncSession = Depends(get_db),
):
    station = KitchenStation(
        restaurant_id=ctx.restaurant_id,
        branch_id=payload.branch_id,
        name=payload.name.strip(),
    )
    db.add(station)
    await db.commit()
    return {"id": station.id, "name": station.name, "branch_id": station.branch_id}


@router.get("/tickets")
async def list_kds_tickets(
    include_completed: bool = False,
    ctx: TenantContext = Depends(require_permissions("kds:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(KitchenTicket, Order, DiningTable)
        .join(Order, KitchenTicket.order_id == Order.id)
        .join(DiningTable, Order.table_id == DiningTable.id)
        .options(selectinload(Order.items))
        .where(KitchenTicket.restaurant_id == ctx.restaurant_id)
        .order_by(KitchenTicket.created_at.asc())
    )
    if ctx.branch_ids:
        stmt = stmt.where(KitchenTicket.branch_id.in_(ctx.branch_ids))
    if not include_completed:
        stmt = stmt.where(KitchenTicket.status.in_(["PENDING", "ACCEPTED", "PREPARING", "READY"]))

    rows = (await db.execute(stmt)).all()
    waiter_ids = {order.waiter_id for _, order, _ in rows if order.waiter_id}
    waiter_map = {}
    if waiter_ids:
        waiters = (await db.execute(select(User).where(User.id.in_(waiter_ids)))).scalars().all()
        waiter_map = {w.id: w.full_name for w in waiters}

    return [
        {
            "ticket_id": ticket.id,
            "order_id": order.id,
            "order_number": order.order_number,
            "round_number": order.round_number,
            "customer_summary": order.customer_summary,
            "waiter_name": waiter_map.get(order.waiter_id) if order.waiter_id else None,
            "branch_id": ticket.branch_id,
            "table_number": table.table_number,
            "status": ticket.status,
            "priority": ticket.priority,
            "notes": order.notes,
            "created_at": ticket.created_at,
            "started_at": ticket.started_at,
            "ready_at": ticket.ready_at,
            "items": [
                {
                    "id": it.id,
                    "item_name": it.item_name,
                    "variant_name": it.variant_name,
                    "modifiers": it.modifiers_json,
                    "quantity": it.quantity,
                    "special_instructions": it.special_instructions,
                }
                for it in order.items
            ],
        }
        for ticket, order, table in rows
    ]


@router.post("/tickets/{order_id}/transition")
async def transition_ticket(
    order_id: uuid.UUID,
    payload: TicketTransition,
    ctx: TenantContext = Depends(require_permissions("kds:write")),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(KitchenTicket, Order)
            .join(Order, KitchenTicket.order_id == Order.id)
            .where(
                KitchenTicket.order_id == order_id,
                KitchenTicket.restaurant_id == ctx.restaurant_id,
            )
        )
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kitchen ticket not found")

    ticket, order = row
    allowed = VALID_TRANSITIONS.get(ticket.status, set())
    if payload.to_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition from {ticket.status} to {payload.to_status}",
        )

    now = datetime.now(UTC)
    prev = ticket.status
    ticket.status = payload.to_status
    order.status = payload.to_status
    if payload.to_status == "ACCEPTED":
        ticket.accepted_at = now
    elif payload.to_status == "PREPARING":
        ticket.started_at = now
    elif payload.to_status == "READY":
        ticket.ready_at = now

    db.add(
        OrderStatusHistory(
            restaurant_id=ctx.restaurant_id,
            order_id=order.id,
            from_status=prev,
            to_status=payload.to_status,
            changed_by_user_id=ctx.user_id,
        )
    )
    await db.commit()
    await hub.broadcast_session(
        order.table_session_id,
        f"kitchen.order.{payload.to_status.lower()}",
        {"order_id": str(order.id), "order_number": order.order_number, "status": payload.to_status},
    )
    await hub.broadcast(
        ctx.restaurant_id,
        ticket.branch_id,
        "order.status_changed",
        {"order_id": str(order.id), "order_number": order.order_number, "status": payload.to_status},
    )
    return {"order_id": order.id, "status": ticket.status}
