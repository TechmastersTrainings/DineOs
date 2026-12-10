import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import io
import time
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base, async_session_factory, get_db
from app.core.dependencies import TenantContext, get_current_tenant
from app.models.billing import Invoice, Payment, Refund
from app.models.foundation import AuditLog, Branch, Restaurant, Role, Staff, User
from app.models.governance import (
    AccountHistory,
    IncidentComment,
    IncidentOccurrence,
    RestaurantActivityLog,
    SupportMessage,
    SupportTicket,
    SystemIncident,
)
from app.models.operations import KitchenTicket
from app.models.ordering import DiningTable, MenuItem, Order, TableQRToken, TableSession
from app.models.platform import Subscription, SubscriptionPlan
from app.modules.audit.service import record_audit_log
from app.modules.governance.service import record_restaurant_activity, report_system_incident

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


class RestaurantSubscriptionAssign(BaseModel):
    plan_id: uuid.UUID
    status: str = Field(default="ACTIVE", pattern="^(TRIAL|ACTIVE|PAST_DUE|CANCELLED)$")
    duration_days: int = Field(default=30, ge=1, le=730)


class IncidentCreate(BaseModel):
    restaurant_id: uuid.UUID | None = None
    affected_module: str = Field(min_length=2, max_length=64)
    error_category: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=3, max_length=1000)
    severity: str = Field(default="HIGH", pattern="^(CRITICAL|HIGH|MEDIUM|LOW|INFO)$")


class IncidentUpdate(BaseModel):
    status: str | None = Field(
        default=None,
        pattern="^(DETECTED|OPEN|INVESTIGATING|ASSIGNED|IN_PROGRESS|RESOLVED|CLOSED|REOPENED)$",
    )
    severity: str | None = Field(default=None, pattern="^(CRITICAL|HIGH|MEDIUM|LOW|INFO)$")
    assigned_to: str | None = Field(default=None, max_length=160)
    resolution_notes: str | None = Field(default=None, max_length=2000)


class IncidentCommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    is_internal: bool = True


class SupportTicketUpdate(BaseModel):
    status: str = Field(pattern="^(OPEN|IN_PROGRESS|WAITING_ON_RESTAURANT|RESOLVED|CLOSED)$")


class SupportMessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.get("/overview")
async def get_platform_overview(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Restaurant).order_by(Restaurant.created_at.desc())
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Restaurant.restaurant_code.ilike(term),
                Restaurant.name.ilike(term),
                Restaurant.email.ilike(term),
            )
        )
    if status_filter and status_filter != "ALL":
        stmt = stmt.where(Restaurant.status == status_filter)

    restaurants = (await db.execute(stmt)).scalars().all()
    rest_counts = (
        await db.execute(
            select(
                func.count(Restaurant.id),
                func.count(case((Restaurant.status == "ACTIVE", 1))),
                func.count(case((Restaurant.status == "SUSPENDED", 1))),
                func.count(case((Restaurant.status == "TRIAL", 1))),
            )
        )
    ).one()
    total_restaurants = int(rest_counts[0] or 0)
    active_restaurants = int(rest_counts[1] or 0)
    suspended_restaurants = int(rest_counts[2] or 0)
    pending_restaurants = int(rest_counts[3] or 0)

    plans = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.monthly_price.asc()))).scalars().all()
    mrr_raw = (
        await db.execute(
            select(func.coalesce(func.sum(SubscriptionPlan.monthly_price), 0))
            .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
            .where(Subscription.status == "ACTIVE")
        )
    ).scalar_one()
    mrr = Decimal(mrr_raw or 0).quantize(Decimal("0.01"))

    branch_counts = dict(
        (await db.execute(select(Branch.restaurant_id, func.count(Branch.id)).group_by(Branch.restaurant_id))).all()
    )
    staff_role_rows = (
        await db.execute(
            select(Role.name, func.count(Staff.id))
            .join(Staff, Staff.role_id == Role.id)
            .where(Staff.deleted_at.is_(None))
            .group_by(Role.name)
        )
    ).all()
    staff_by_role = {r: int(c) for r, c in staff_role_rows}

    counts_row = (
        await db.execute(
            select(
                select(func.count(Order.id)).scalar_subquery().label("total_orders"),
                select(func.count(Payment.id)).where(Payment.status == "CAPTURED").scalar_subquery().label("total_payments"),
                select(func.count(SupportTicket.id))
                .where(SupportTicket.status.notin_(["RESOLVED", "CLOSED"]))
                .scalar_subquery()
                .label("open_support_tickets"),
            )
        )
    ).one()
    total_orders = int(counts_row.total_orders or 0)
    total_payments = int(counts_row.total_payments or 0)
    open_support_tickets = int(counts_row.open_support_tickets or 0)
    open_incidents_rows = (
        await db.execute(select(SystemIncident).where(SystemIncident.status.notin_(["RESOLVED", "CLOSED"])))
    ).scalars().all()
    critical_incidents = sum(1 for i in open_incidents_rows if i.severity == "CRITICAL")
    affected_restaurants = len({i.restaurant_id for i in open_incidents_rows if i.restaurant_id})

    audit_rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(25))
    ).scalars().all()

    return {
        "total_restaurants": total_restaurants,
        "active_restaurants": active_restaurants,
        "suspended_restaurants": suspended_restaurants,
        "pending_restaurants": pending_restaurants,
        "total_staff": sum(staff_by_role.values()),
        "staff_by_role": staff_by_role,
        "total_orders": total_orders,
        "total_payments": total_payments,
        "open_support_tickets": open_support_tickets,
        "open_incidents": len(open_incidents_rows),
        "critical_incidents": critical_incidents,
        "affected_restaurants": affected_restaurants,
        "platform_mrr": float(mrr),
        "restaurants": [
            {
                "id": r.id,
                "restaurant_code": r.restaurant_code,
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


async def _log_profile_view_bg(restaurant_id: uuid.UUID, user_id: uuid.UUID) -> None:
    try:
        async with async_session_factory() as db:
            await record_audit_log(
                db,
                restaurant_id=restaurant_id,
                actor_user_id=user_id,
                action="SUPER_ADMIN_VIEWED_PROFILE",
                resource_type="restaurant",
                resource_id=str(restaurant_id),
            )
            await db.commit()
    except Exception:
        pass


@router.get("/restaurants/{restaurant_id}/profile")
async def get_restaurant_profile(
    restaurant_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))).scalar_one_or_none()
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")

    background_tasks.add_task(_log_profile_view_bg, restaurant.id, ctx.user_id)

    branches = (
        await db.execute(select(Branch).where(Branch.restaurant_id == restaurant.id, Branch.deleted_at.is_(None)))
    ).scalars().all()
    sub_row = (
        await db.execute(
            select(Subscription, SubscriptionPlan)
            .join(SubscriptionPlan, Subscription.plan_id == SubscriptionPlan.id)
            .where(Subscription.restaurant_id == restaurant.id)
        )
    ).first()

    staff_rows = (
        await db.execute(
            select(Staff, User, Role)
            .join(User, Staff.user_id == User.id)
            .join(Role, Staff.role_id == Role.id)
            .where(Staff.restaurant_id == restaurant.id, Staff.deleted_at.is_(None))
            .order_by(Staff.created_at.asc())
        )
    ).all()
    account_history = (
        await db.execute(
            select(AccountHistory)
            .where(AccountHistory.restaurant_id == restaurant.id)
            .order_by(AccountHistory.created_at.desc())
            .limit(50)
        )
    ).scalars().all()

    counts_row = (
        await db.execute(
            select(
                select(func.count(DiningTable.id))
                .where(DiningTable.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("total_tables"),
                select(func.count(TableSession.id))
                .where(TableSession.restaurant_id == restaurant.id, TableSession.status != "CLOSED")
                .scalar_subquery()
                .label("active_sessions"),
                select(func.count(TableQRToken.id))
                .where(TableQRToken.restaurant_id == restaurant.id, TableQRToken.is_active.is_(True))
                .scalar_subquery()
                .label("qr_count"),
                select(func.count(MenuItem.id))
                .where(MenuItem.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("menu_count"),
                select(func.count(KitchenTicket.id))
                .where(KitchenTicket.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("kitchen_tickets"),
                select(func.coalesce(func.sum(case((Order.status.in_(["PENDING", "ACCEPTED", "PREPARING", "READY"]), 1), else_=0)), 0))
                .where(Order.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("active_orders"),
                select(func.coalesce(func.sum(case((Order.status == "SERVED", 1), else_=0)), 0))
                .where(Order.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("completed_orders"),
                select(func.coalesce(func.sum(case((Order.status == "CANCELLED", 1), else_=0)), 0))
                .where(Order.restaurant_id == restaurant.id)
                .scalar_subquery()
                .label("cancelled_orders"),
            )
        )
    ).one()
    total_tables = int(counts_row.total_tables or 0)
    active_sessions = int(counts_row.active_sessions or 0)
    qr_count = int(counts_row.qr_count or 0)
    menu_count = int(counts_row.menu_count or 0)
    kitchen_tickets = int(counts_row.kitchen_tickets or 0)
    active_orders = int(counts_row.active_orders or 0)
    completed_orders = int(counts_row.completed_orders or 0)
    cancelled_orders = int(counts_row.cancelled_orders or 0)

    payments = (
        await db.execute(
            select(Payment).where(Payment.restaurant_id == restaurant.id).order_by(Payment.created_at.desc()).limit(30)
        )
    ).scalars().all()
    invoices = (
        await db.execute(
            select(Invoice).where(Invoice.restaurant_id == restaurant.id).order_by(Invoice.created_at.desc()).limit(30)
        )
    ).scalars().all()
    refunds = (
        await db.execute(
            select(Refund).where(Refund.restaurant_id == restaurant.id).order_by(Refund.created_at.desc()).limit(20)
        )
    ).scalars().all()

    incidents = (
        await db.execute(
            select(SystemIncident)
            .where(SystemIncident.restaurant_id == restaurant.id)
            .order_by(SystemIncident.last_seen_at.desc())
        )
    ).scalars().all()
    tickets = (
        await db.execute(
            select(SupportTicket)
            .where(SupportTicket.restaurant_id == restaurant.id)
            .order_by(SupportTicket.created_at.desc())
        )
    ).scalars().all()
    activity = (
        await db.execute(
            select(RestaurantActivityLog)
            .where(RestaurantActivityLog.restaurant_id == restaurant.id)
            .order_by(RestaurantActivityLog.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    audit_logs = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.restaurant_id == restaurant.id)
            .order_by(AuditLog.created_at.desc())
            .limit(50)
        )
    ).scalars().all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "restaurant_code": restaurant.restaurant_code,
            "name": restaurant.name,
            "slug": restaurant.slug,
            "email": restaurant.email,
            "phone": restaurant.phone,
            "gstin": restaurant.gstin,
            "status": restaurant.status,
            "created_at": restaurant.created_at,
            "subscription": {
                "plan_name": sub_row[1].name,
                "monthly_price": float(sub_row[1].monthly_price),
                "status": sub_row[0].status,
                "current_period_end": sub_row[0].current_period_end,
            }
            if sub_row
            else None,
            "branches": [{"id": b.id, "name": b.name, "code": b.code, "city": b.city} for b in branches],
        },
        "accounts": [
            {
                "id": st.id,
                "staff_code": st.staff_code,
                "full_name": usr.full_name,
                "email": usr.email,
                "role": rl.name,
                "is_active": st.is_active,
                "last_login_at": st.last_login_at,
                "last_active_at": st.last_active_at,
                "created_at": st.created_at,
            }
            for st, usr, rl in staff_rows
        ],
        "account_history": [
            {
                "id": h.id,
                "event_type": h.event_type,
                "previous_value": h.previous_value,
                "new_value": h.new_value,
                "created_at": h.created_at,
            }
            for h in account_history
        ],
        "operations": {
            "total_tables": total_tables,
            "active_sessions": active_sessions,
            "qr_codes_generated": qr_count,
            "menu_items": menu_count,
            "active_orders": active_orders,
            "completed_orders": completed_orders,
            "cancelled_orders": cancelled_orders,
            "kitchen_tickets": kitchen_tickets,
        },
        "financials": {
            "total_collected": float(sum((Decimal(p.amount) for p in payments if p.status == "CAPTURED"), Decimal("0.00"))),
            "payments": [
                {"id": p.id, "method": p.method, "amount": float(p.amount), "status": p.status, "created_at": p.created_at}
                for p in payments
            ],
            "invoices": [
                {"id": inv.id, "invoice_number": inv.invoice_number, "total_amount": float(inv.total_amount), "payment_status": inv.payment_status, "created_at": inv.created_at}
                for inv in invoices
            ],
            "refunds": [
                {"id": rf.id, "amount": float(rf.amount), "reason": rf.reason, "status": rf.status, "created_at": rf.created_at}
                for rf in refunds
            ],
        },
        "incidents": [
            {
                "id": inc.id,
                "incident_code": inc.incident_code,
                "affected_module": inc.affected_module,
                "error_category": inc.error_category,
                "description": inc.description,
                "severity": inc.severity,
                "status": inc.status,
                "frequency": inc.frequency,
                "assigned_to": inc.assigned_to,
                "resolution_notes": inc.resolution_notes,
                "first_seen_at": inc.first_seen_at,
                "last_seen_at": inc.last_seen_at,
                "resolved_at": inc.resolved_at,
            }
            for inc in incidents
        ],
        "support_tickets": [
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
        ],
        "activity_timeline": [
            {
                "id": a.id,
                "event_code": a.event_code,
                "category": a.category,
                "severity": a.severity,
                "description": a.description,
                "actor_account_ref": a.actor_account_ref,
                "related_ref": a.related_ref,
                "resolution_status": a.resolution_status,
                "created_at": a.created_at,
            }
            for a in activity
        ],
        "audit_logs": [
            {
                "id": lg.id,
                "action": lg.action,
                "resource_type": lg.resource_type,
                "resource_id": lg.resource_id,
                "metadata": lg.metadata_json,
                "created_at": lg.created_at,
            }
            for lg in audit_logs
        ],
    }


@router.get("/restaurants/{restaurant_id}/activity")
async def list_restaurant_activity(
    restaurant_id: uuid.UUID,
    category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    q: str | None = Query(default=None),
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(RestaurantActivityLog)
        .where(RestaurantActivityLog.restaurant_id == restaurant_id)
        .order_by(RestaurantActivityLog.created_at.desc())
        .limit(200)
    )
    if category and category != "ALL":
        stmt = stmt.where(RestaurantActivityLog.category == category)
    if severity and severity != "ALL":
        stmt = stmt.where(RestaurantActivityLog.severity == severity)
    if q:
        stmt = stmt.where(RestaurantActivityLog.description.ilike(f"%{q.strip()}%"))
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": a.id,
            "event_code": a.event_code,
            "category": a.category,
            "severity": a.severity,
            "description": a.description,
            "actor_account_ref": a.actor_account_ref,
            "related_ref": a.related_ref,
            "resolution_status": a.resolution_status,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.get("/restaurants/{restaurant_id}/activity/export.csv")
async def export_restaurant_activity_csv(
    restaurant_id: uuid.UUID,
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(RestaurantActivityLog)
            .where(RestaurantActivityLog.restaurant_id == restaurant_id)
            .order_by(RestaurantActivityLog.created_at.asc())
        )
    ).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Event Code", "Category", "Severity", "Description", "Actor Ref", "Related Ref", "Resolution", "Timestamp"])
    for a in rows:
        writer.writerow([a.event_code, a.category, a.severity, a.description, a.actor_account_ref or "", a.related_ref or "", a.resolution_status or "", a.created_at.isoformat()])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=restaurant-{restaurant_id}-activity.csv"},
    )


@router.get("/incidents")
async def list_incidents(
    status_filter: str | None = Query(default=None),
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(SystemIncident, Restaurant)
        .outerjoin(Restaurant, SystemIncident.restaurant_id == Restaurant.id)
        .order_by(SystemIncident.last_seen_at.desc())
        .limit(100)
    )
    if status_filter and status_filter != "ALL":
        stmt = stmt.where(SystemIncident.status == status_filter)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": inc.id,
            "incident_code": inc.incident_code,
            "restaurant_id": inc.restaurant_id,
            "restaurant_code": rest.restaurant_code if rest else None,
            "restaurant_name": rest.name if rest else "Platform",
            "affected_module": inc.affected_module,
            "error_category": inc.error_category,
            "description": inc.description,
            "severity": inc.severity,
            "status": inc.status,
            "frequency": inc.frequency,
            "assigned_to": inc.assigned_to,
            "resolution_notes": inc.resolution_notes,
            "first_seen_at": inc.first_seen_at,
            "last_seen_at": inc.last_seen_at,
            "resolved_at": inc.resolved_at,
        }
        for inc, rest in rows
    ]


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
async def create_or_group_incident(
    payload: IncidentCreate,
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    inc = await report_system_incident(
        db,
        restaurant_id=payload.restaurant_id,
        affected_module=payload.affected_module,
        error_category=payload.error_category,
        description=payload.description,
        severity=payload.severity,
    )
    await db.commit()
    return {
        "id": inc.id,
        "incident_code": inc.incident_code,
        "frequency": inc.frequency,
        "status": inc.status,
    }


@router.patch("/incidents/{incident_id}")
async def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    inc = (await db.execute(select(SystemIncident).where(SystemIncident.id == incident_id))).scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if payload.status is not None:
        inc.status = payload.status
        if payload.status in {"RESOLVED", "CLOSED"}:
            inc.resolved_at = datetime.now(UTC)
    if payload.severity is not None:
        inc.severity = payload.severity
    if payload.assigned_to is not None:
        inc.assigned_to = payload.assigned_to
    if payload.resolution_notes is not None:
        inc.resolution_notes = payload.resolution_notes

    if inc.restaurant_id and payload.status in {"RESOLVED", "CLOSED"}:
        await record_restaurant_activity(
            db,
            restaurant_id=inc.restaurant_id,
            category="RESOLUTION",
            severity="INFO",
            description=f"Incident {inc.incident_code} marked {payload.status}: {inc.resolution_notes or 'Resolved by engineering'}",
            related_ref=inc.incident_code,
            resolution_status=payload.status,
        )
    await record_audit_log(
        db,
        restaurant_id=inc.restaurant_id,
        actor_user_id=ctx.user_id,
        action="INCIDENT_UPDATED",
        resource_type="system_incident",
        resource_id=str(inc.id),
        metadata={"status": inc.status},
    )
    await db.commit()
    return {"id": inc.id, "incident_code": inc.incident_code, "status": inc.status}


@router.post("/incidents/{incident_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_incident_comment(
    incident_id: uuid.UUID,
    payload: IncidentCommentCreate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    inc = (await db.execute(select(SystemIncident).where(SystemIncident.id == incident_id))).scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    c = IncidentComment(
        incident_id=inc.id,
        author_user_id=ctx.user_id,
        author_name="Platform Admin",
        is_internal=payload.is_internal,
        body=payload.body.strip(),
    )
    db.add(c)
    await db.commit()
    return {"id": c.id, "body": c.body}


@router.get("/support-tickets")
async def list_all_support_tickets(
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(SupportTicket, Restaurant)
            .join(Restaurant, SupportTicket.restaurant_id == Restaurant.id)
            .order_by(SupportTicket.created_at.desc())
            .limit(100)
        )
    ).all()
    return [
        {
            "id": t.id,
            "ticket_code": t.ticket_code,
            "restaurant_id": t.restaurant_id,
            "restaurant_code": r.restaurant_code,
            "restaurant_name": r.name,
            "subject": t.subject,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "created_at": t.created_at,
        }
        for t, r in rows
    ]


@router.patch("/support-tickets/{ticket_id}")
async def update_support_ticket(
    ticket_id: uuid.UUID,
    payload: SupportTicketUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    t = (await db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    t.status = payload.status
    await record_restaurant_activity(
        db,
        restaurant_id=t.restaurant_id,
        category="SUPPORT",
        description=f"Support ticket {t.ticket_code} status changed to {t.status}.",
        related_ref=t.ticket_code,
        resolution_status=t.status,
    )
    await db.commit()
    return {"id": t.id, "status": t.status}


@router.post("/support-tickets/{ticket_id}/messages", status_code=status.HTTP_201_CREATED)
async def reply_support_ticket(
    ticket_id: uuid.UUID,
    payload: SupportMessageCreate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    t = (await db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    msg = SupportMessage(
        ticket_id=t.id,
        sender_user_id=ctx.user_id,
        sender_name="DineOS Support",
        sender_role="SUPER_ADMIN",
        body=payload.body.strip(),
    )
    db.add(msg)
    await db.commit()
    return {"id": msg.id, "body": msg.body}


@router.get("/health")
async def get_system_health(
    _ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    await db.execute(text("SELECT 1"))
    db_ms = int((time.perf_counter() - start) * 1000)
    open_incidents = int(
        (
            await db.execute(
                select(func.count(SystemIncident.id)).where(SystemIncident.status.notin_(["RESOLVED", "CLOSED"]))
            )
        ).scalar_one()
    )
    return {
        "database": {"status": "HEALTHY", "latency_ms": db_ms},
        "api": {"status": "HEALTHY"},
        "open_incidents": open_incidents,
        "checked_at": datetime.now(UTC),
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
    prev = restaurant.status
    restaurant.status = payload.status
    await record_restaurant_activity(
        db,
        restaurant_id=restaurant.id,
        category="ADMIN",
        description=f"Platform Admin changed restaurant status from {prev} to {payload.status}.",
        related_ref=restaurant.restaurant_code,
    )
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


@router.delete("/restaurants/{restaurant_id}")
async def delete_restaurant(
    restaurant_id: uuid.UUID,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))).scalar_one_or_none()
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")

    rest_code = restaurant.restaurant_code
    rest_name = restaurant.name
    if db.bind and db.bind.dialect.name == "postgresql":
        # Clear order_items first because OrderItem.menu_item_id uses ON DELETE RESTRICT.
        from app.models.ordering import OrderItem

        await db.execute(OrderItem.__table__.delete().where(OrderItem.restaurant_id == restaurant_id))
        await db.execute(Restaurant.__table__.delete().where(Restaurant.id == restaurant_id))
    else:
        for tbl in reversed(Base.metadata.sorted_tables):
            if tbl.name == "restaurants":
                continue
            if "restaurant_id" in tbl.c:
                await db.execute(tbl.delete().where(tbl.c.restaurant_id == restaurant_id))
        await db.execute(Restaurant.__table__.delete().where(Restaurant.id == restaurant_id))
    await record_audit_log(
        db,
        restaurant_id=None,
        actor_user_id=ctx.user_id,
        action="PLATFORM_RESTAURANT_DELETED",
        resource_type="restaurant",
        resource_id=str(restaurant_id),
        metadata={"restaurant_code": rest_code, "name": rest_name},
    )
    await db.commit()
    return {"deleted": True, "id": str(restaurant_id), "restaurant_code": rest_code}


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


@router.patch("/restaurants/{restaurant_id}/subscription")
async def assign_restaurant_subscription(
    restaurant_id: uuid.UUID,
    payload: RestaurantSubscriptionAssign,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    restaurant = (await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))).scalar_one_or_none()
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == payload.plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription plan not found")

    sub = (await db.execute(select(Subscription).where(Subscription.restaurant_id == restaurant_id))).scalar_one_or_none()
    period_end = datetime.now(UTC) + timedelta(days=payload.duration_days)
    if sub:
        sub.plan_id = plan.id
        sub.status = payload.status
        sub.current_period_end = period_end
    else:
        sub = Subscription(
            restaurant_id=restaurant_id,
            plan_id=plan.id,
            status=payload.status,
            current_period_end=period_end,
        )
        db.add(sub)

    if payload.status == "ACTIVE":
        restaurant.status = "ACTIVE"

    await record_restaurant_activity(
        db,
        restaurant_id=restaurant.id,
        category="ADMIN",
        description=f"Subscription assigned: {plan.name} ({payload.status}) for {payload.duration_days} days.",
        related_ref=restaurant.restaurant_code,
    )
    await record_audit_log(
        db,
        restaurant_id=restaurant.id,
        actor_user_id=ctx.user_id,
        action="SUBSCRIPTION_ASSIGNED",
        resource_type="subscription",
        metadata={"plan_name": plan.name, "status": payload.status, "duration_days": payload.duration_days},
    )
    await db.commit()
    return {"restaurant_id": str(restaurant.id), "plan_name": plan.name, "status": sub.status, "current_period_end": sub.current_period_end}
