import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_branch_access, get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.models.tables import TableReservation
from app.modules.reservations.schemas import (
    PublicReservationRequest,
    PublicReservationResponse,
    ReservationDetailResponse,
    ReservationStatusUpdateRequest,
    StaffReservationCreateRequest,
)
from app.modules.reservations.service import (
    create_public_reservation,
    create_staff_reservation,
    update_reservation_status,
)

reservations_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/reservations",
    tags=["Reservations"],
)
public_reservations_router = APIRouter(
    prefix="/public/restaurants/{restaurant_slug}/reservations",
    tags=["Public Reservations"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@reservations_router.post("", response_model=ReservationDetailResponse, status_code=201)
def create_reservation_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: StaffReservationCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReservationDetailResponse:
    return ReservationDetailResponse.model_validate(
        create_staff_reservation(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@reservations_router.get("", response_model=list[ReservationDetailResponse])
def list_reservations_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReservationDetailResponse]:
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    rows = db.scalars(
        select(TableReservation)
        .where(
            TableReservation.restaurant_id == restaurant_id,
            TableReservation.branch_id == branch_id,
        )
        .order_by(TableReservation.reserved_for.asc())
    ).all()
    return [ReservationDetailResponse.model_validate(r) for r in rows]


@reservations_router.post(
    "/{reservation_id}/status",
    response_model=ReservationDetailResponse,
)
def update_status_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    reservation_id: uuid.UUID,
    payload: ReservationStatusUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReservationDetailResponse:
    return ReservationDetailResponse.model_validate(
        update_reservation_status(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            reservation_id=reservation_id,
            new_status=payload.status,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@public_reservations_router.post("", response_model=PublicReservationResponse, status_code=201)
def public_reservation_endpoint(
    restaurant_slug: str,
    payload: PublicReservationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicReservationResponse:
    enforce_rate_limit(request, scope="public_reservation", limit=15)
    return create_public_reservation(db, restaurant_slug=restaurant_slug, payload=payload)
