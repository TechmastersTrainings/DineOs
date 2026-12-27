import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.auth import User
from app.models.employees import AttendanceRecord, LeaveRequest, ShiftSchedule
from app.models.enums import UserRole
from app.models.menu import CustomerOrder
from app.modules.employees.schemas import (
    EmployeePerformanceResponse,
    LeaveCreateRequest,
    ShiftCreateRequest,
)


def _ensure_manager_or_owner(actor: AuthenticatedUser) -> None:
    if actor.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(
            message="This action is restricted to Managers and Owners.",
            status_code=403,
            code="FORBIDDEN",
        )


def _hours(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def create_shift(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ShiftCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> ShiftSchedule:
    _ensure_manager_or_owner(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    target = db.scalar(
        select(User).where(User.id == payload.user_id, User.restaurant_id == restaurant_id)
    )
    if target is None:
        raise AppError(message="Employee not found in this restaurant.", status_code=404)

    shift = ShiftSchedule(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        user_id=target.id,
        shift_date=payload.shift_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        role_label=payload.role_label.strip() if payload.role_label else target.role.value,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(shift)
    db.flush()
    record_audit_log(
        db,
        action="employees.shift_created",
        resource_type="shift_schedule",
        resource_id=shift.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(shift)
    return shift


def list_shifts(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[ShiftSchedule]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    query = select(ShiftSchedule).where(
        ShiftSchedule.restaurant_id == restaurant_id,
        ShiftSchedule.branch_id == branch_id,
    )
    if actor.role == UserRole.WAITER:
        query = query.where(ShiftSchedule.user_id == actor.user.id)
    return list(db.scalars(query.order_by(ShiftSchedule.shift_date.desc())).all())


def check_in(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    notes: str | None,
) -> AttendanceRecord:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    now = datetime.now(UTC)
    existing_open = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.user_id == actor.user.id,
            AttendanceRecord.branch_id == branch_id,
            AttendanceRecord.check_out_at.is_(None),
        )
    )
    if existing_open is not None:
        return existing_open

    rec = AttendanceRecord(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        user_id=actor.user.id,
        work_date=now.date(),
        check_in_at=now,
        hours_worked=Decimal("0.00"),
        status="PRESENT",
        notes=notes.strip() if notes else None,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def check_out(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> AttendanceRecord:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    rec = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.user_id == actor.user.id,
            AttendanceRecord.branch_id == branch_id,
            AttendanceRecord.check_out_at.is_(None),
        )
    )
    if rec is None:
        raise AppError(message="No active check-in found.", status_code=404)
    now = datetime.now(UTC)
    rec.check_out_at = now
    elapsed = (_as_utc(now) - _as_utc(rec.check_in_at)).total_seconds() / 3600.0
    rec.hours_worked = _hours(Decimal(str(max(0.0, elapsed))))
    db.commit()
    db.refresh(rec)
    return rec


def list_attendance(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[AttendanceRecord]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    query = select(AttendanceRecord).where(
        AttendanceRecord.restaurant_id == restaurant_id,
        AttendanceRecord.branch_id == branch_id,
    )
    if actor.role == UserRole.WAITER:
        query = query.where(AttendanceRecord.user_id == actor.user.id)
    return list(db.scalars(query.order_by(AttendanceRecord.check_in_at.desc())).all())


def create_leave_request(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: LeaveCreateRequest,
    actor: AuthenticatedUser,
) -> LeaveRequest:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    req = LeaveRequest(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        user_id=actor.user.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason.strip(),
        status="PENDING",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


def review_leave_request(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    leave_id: uuid.UUID,
    decision: str,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> LeaveRequest:
    _ensure_manager_or_owner(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    req = db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.id == leave_id,
            LeaveRequest.restaurant_id == restaurant_id,
            LeaveRequest.branch_id == branch_id,
        )
    )
    if req is None:
        raise AppError(message="Leave request not found.", status_code=404)
    req.status = decision
    req.reviewed_by_user_id = actor.user.id
    req.reviewed_at = datetime.now(UTC)
    record_audit_log(
        db,
        action=f"employees.leave_{decision.lower()}",
        resource_type="leave_request",
        resource_id=req.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(req)
    return req


def get_employee_performance(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[EmployeePerformanceResponse]:
    _ensure_manager_or_owner(actor)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    users = list(db.scalars(select(User).where(User.restaurant_id == restaurant_id)).all())
    shifts = list(
        db.scalars(
            select(ShiftSchedule).where(
                ShiftSchedule.restaurant_id == restaurant_id,
                ShiftSchedule.branch_id == branch_id,
            )
        ).all()
    )
    attendance = list(
        db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.restaurant_id == restaurant_id,
                AttendanceRecord.branch_id == branch_id,
            )
        ).all()
    )
    orders = list(
        db.scalars(
            select(CustomerOrder).where(
                CustomerOrder.restaurant_id == restaurant_id,
                CustomerOrder.branch_id == branch_id,
            )
        ).all()
    )

    results: list[EmployeePerformanceResponse] = []
    for u in users:
        u_shifts = sum(1 for s in shifts if s.user_id == u.id)
        u_att = [a for a in attendance if a.user_id == u.id]
        u_hours = _hours(sum((Decimal(a.hours_worked) for a in u_att), Decimal("0.00")))
        u_orders = sum(1 for o in orders if o.assigned_waiter_id == u.id)
        results.append(
            EmployeePerformanceResponse(
                user_id=u.id,
                full_name=u.full_name,
                role=u.role.value,
                shifts_count=u_shifts,
                attendance_days=len(u_att),
                total_hours_worked=u_hours,
                orders_assigned=u_orders,
            )
        )
    return results
