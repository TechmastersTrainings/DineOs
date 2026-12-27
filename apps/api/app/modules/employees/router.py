import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_branch_access, get_current_user
from app.models.employees import LeaveRequest
from app.models.enums import UserRole
from app.modules.employees.schemas import (
    AttendanceResponse,
    CheckInRequest,
    EmployeePerformanceResponse,
    LeaveCreateRequest,
    LeaveResponse,
    LeaveReviewRequest,
    ShiftCreateRequest,
    ShiftResponse,
)
from app.modules.employees.service import (
    check_in,
    check_out,
    create_leave_request,
    create_shift,
    get_employee_performance,
    list_attendance,
    list_shifts,
    review_leave_request,
)

employees_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/employees",
    tags=["Employees & Attendance"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@employees_router.post("/shifts", response_model=ShiftResponse, status_code=201)
def create_shift_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ShiftCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShiftResponse:
    return ShiftResponse.model_validate(
        create_shift(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@employees_router.get("/shifts", response_model=list[ShiftResponse])
def list_shifts_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShiftResponse]:
    return [
        ShiftResponse.model_validate(s)
        for s in list_shifts(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    ]


@employees_router.post("/check-in", response_model=AttendanceResponse, status_code=201)
def check_in_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: CheckInRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttendanceResponse:
    return AttendanceResponse.model_validate(
        check_in(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
            notes=payload.notes,
        )
    )


@employees_router.post("/check-out", response_model=AttendanceResponse)
def check_out_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttendanceResponse:
    return AttendanceResponse.model_validate(
        check_out(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    )


@employees_router.get("/attendance", response_model=list[AttendanceResponse])
def list_attendance_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AttendanceResponse]:
    return [
        AttendanceResponse.model_validate(a)
        for a in list_attendance(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@employees_router.post("/leaves", response_model=LeaveResponse, status_code=201)
def create_leave_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: LeaveCreateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeaveResponse:
    return LeaveResponse.model_validate(
        create_leave_request(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
        )
    )


@employees_router.get("/leaves", response_model=list[LeaveResponse])
def list_leaves_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LeaveResponse]:
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    query = select(LeaveRequest).where(
        LeaveRequest.restaurant_id == restaurant_id,
        LeaveRequest.branch_id == branch_id,
    )
    if current.role == UserRole.WAITER:
        query = query.where(LeaveRequest.user_id == current.user.id)
    rows = db.scalars(query.order_by(LeaveRequest.created_at.desc())).all()
    return [LeaveResponse.model_validate(r) for r in rows]


@employees_router.post("/leaves/{leave_id}/review", response_model=LeaveResponse)
def review_leave_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    leave_id: uuid.UUID,
    payload: LeaveReviewRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeaveResponse:
    return LeaveResponse.model_validate(
        review_leave_request(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            leave_id=leave_id,
            decision=payload.decision,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@employees_router.get("/performance", response_model=list[EmployeePerformanceResponse])
def performance_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmployeePerformanceResponse]:
    return get_employee_performance(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )
