import secrets
import uuid
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.enums import TableStatus, UserRole
from app.models.tables import DiningTable, TableReservation
from app.models.tenant import Branch, Restaurant
from app.modules.reservations.schemas import (
    PublicReservationRequest,
    PublicReservationResponse,
    StaffReservationCreateRequest,
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _gen_code() -> str:
    return f"RES-{secrets.token_hex(3).upper()}"


def create_staff_reservation(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: StaffReservationCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> TableReservation:
    if actor.role == UserRole.WAITER:
        raise AppError(message="Waiters cannot create reservations.", status_code=403)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.id == payload.table_id,
            DiningTable.restaurant_id == restaurant_id,
            DiningTable.branch_id == branch_id,
        )
    )
    if table is None:
        raise AppError(message="Table not found in this branch.", status_code=404)

    status = "WAITLIST" if payload.is_waitlist else "CONFIRMED"
    reservation = TableReservation(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table.id,
        guest_name=payload.guest_name.strip(),
        guest_phone=payload.guest_phone.strip(),
        guest_count=payload.guest_count,
        reserved_for=payload.reserved_for,
        status=status,
        confirmation_code=_gen_code(),
        deposit_amount=_money(Decimal(payload.deposit_amount)),
        is_waitlist=payload.is_waitlist,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(reservation)
    if not payload.is_waitlist:
        table.status = TableStatus.RESERVED
    db.flush()
    record_audit_log(
        db,
        action="reservations.created",
        resource_type="table_reservation",
        resource_id=reservation.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"code": reservation.confirmation_code, "status": status},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def update_reservation_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    reservation_id: uuid.UUID,
    new_status: str,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> TableReservation:
    if actor.role == UserRole.WAITER:
        raise AppError(message="Waiters cannot update reservation status.", status_code=403)
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    res = db.scalar(
        select(TableReservation).where(
            TableReservation.id == reservation_id,
            TableReservation.restaurant_id == restaurant_id,
            TableReservation.branch_id == branch_id,
        )
    )
    if res is None:
        raise AppError(message="Reservation not found.", status_code=404)

    res.status = new_status
    table = db.get(DiningTable, res.table_id)
    if table is not None:
        if new_status == "SEATED":
            table.status = TableStatus.OCCUPIED
        elif new_status in {"CANCELLED", "NO_SHOW"} and table.status == TableStatus.RESERVED:
            table.status = TableStatus.AVAILABLE

    record_audit_log(
        db,
        action="reservations.status_changed",
        resource_type="table_reservation",
        resource_id=res.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"status": new_status},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(res)
    return res


def create_public_reservation(
    db: Session,
    *,
    restaurant_slug: str,
    payload: PublicReservationRequest,
) -> PublicReservationResponse:
    if not payload.consent_accepted:
        raise AppError(
            message="Please accept the privacy and booking consent to reserve a table.",
            status_code=400,
            code="CONSENT_REQUIRED",
        )
    restaurant = db.scalar(
        select(Restaurant).where(
            Restaurant.slug == restaurant_slug,
            Restaurant.is_active.is_(True),
        )
    )
    if restaurant is None:
        raise AppError(message="Restaurant not found.", status_code=404)

    branch = db.scalar(
        select(Branch).where(Branch.restaurant_id == restaurant.id, Branch.is_active.is_(True))
    )
    if branch is None:
        raise AppError(message="No active branch available.", status_code=404)

    table = db.scalar(
        select(DiningTable)
        .where(
            DiningTable.branch_id == branch.id,
            DiningTable.is_active.is_(True),
            DiningTable.capacity >= payload.guest_count,
        )
        .order_by(DiningTable.capacity.asc())
    )
    if table is None:
        raise AppError(
            message="No suitable table available for the requested guest count.",
            status_code=409,
            code="NO_TABLE_AVAILABLE",
        )

    is_waitlist = table.status != TableStatus.AVAILABLE
    code = _gen_code()
    res = TableReservation(
        restaurant_id=restaurant.id,
        branch_id=branch.id,
        table_id=table.id,
        guest_name=payload.guest_name.strip(),
        guest_phone=payload.guest_phone.strip(),
        guest_count=payload.guest_count,
        reserved_for=payload.reserved_for,
        status="WAITLIST" if is_waitlist else "CONFIRMED",
        confirmation_code=code,
        deposit_amount=Decimal("0.00"),
        is_waitlist=is_waitlist,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(res)
    if not is_waitlist:
        table.status = TableStatus.RESERVED
    db.commit()
    return PublicReservationResponse(
        confirmation_code=code,
        status=res.status,
        table_number=table.table_number,
        reserved_for=res.reserved_for,
        guest_count=res.guest_count,
    )
