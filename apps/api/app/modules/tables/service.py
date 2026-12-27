import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_branch_access
from app.models.auth import User
from app.models.enums import TableStatus, UserRole
from app.models.tables import DiningTable, TableReservation, TableSession
from app.models.tenant import Branch, Floor, Restaurant
from app.modules.tables.schemas import (
    PublicQrSessionResponse,
    PublicQrTableResponse,
    ReservationCreateRequest,
    TableCreateRequest,
    TableSessionOpenRequest,
    TableUpdateRequest,
)


def _generate_qr_token() -> str:
    """High-entropy, URL-safe, unguessable QR token (256 bits)."""
    return secrets.token_urlsafe(32)


def _generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def _get_branch_verified(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> Branch:
    branch = db.scalar(
        select(Branch).where(Branch.id == branch_id, Branch.restaurant_id == restaurant_id)
    )
    if branch is None:
        raise AppError(message="Branch not found.", status_code=404, code="BRANCH_NOT_FOUND")
    return branch


def _get_table_verified(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
) -> DiningTable:
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.id == table_id,
            DiningTable.branch_id == branch_id,
            DiningTable.restaurant_id == restaurant_id,
        )
    )
    if table is None:
        raise AppError(message="Table not found.", status_code=404, code="TABLE_NOT_FOUND")
    return table


def _validate_waiter(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    waiter_id: uuid.UUID | None,
) -> None:
    if waiter_id is None:
        return
    waiter = db.scalar(
        select(User).where(
            User.id == waiter_id,
            User.restaurant_id == restaurant_id,
            User.role == UserRole.WAITER,
            User.is_active.is_(True),
        )
    )
    if waiter is None:
        raise AppError(
            message="Assigned waiter must be an active waiter in this restaurant.",
            status_code=400,
            code="INVALID_WAITER",
        )


def _validate_floor(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    floor_id: uuid.UUID | None,
) -> None:
    if floor_id is None:
        return
    floor = db.scalar(
        select(Floor).where(
            Floor.id == floor_id,
            Floor.branch_id == branch_id,
            Floor.restaurant_id == restaurant_id,
        )
    )
    if floor is None:
        raise AppError(
            message="Selected floor does not belong to this branch.",
            status_code=400,
            code="INVALID_FLOOR",
        )


def create_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: TableCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot create tables.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_verified(db, restaurant_id=restaurant_id, branch_id=branch_id)
    _validate_floor(db, restaurant_id=restaurant_id, branch_id=branch_id, floor_id=payload.floor_id)
    _validate_waiter(db, restaurant_id=restaurant_id, waiter_id=payload.assigned_waiter_id)

    table_num = payload.table_number.strip().upper()
    dup = db.scalar(
        select(DiningTable.id).where(
            DiningTable.branch_id == branch_id,
            DiningTable.table_number == table_num,
        )
    )
    if dup is not None:
        raise AppError(
            message=f"Table '{table_num}' already exists in this branch.",
            status_code=409,
            code="TABLE_NUMBER_EXISTS",
        )

    table = DiningTable(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        floor_id=payload.floor_id,
        table_number=table_num,
        label=payload.label.strip() if payload.label else None,
        capacity=payload.capacity,
        status=TableStatus.AVAILABLE,
        qr_token=_generate_qr_token(),
        qr_rotated_at=datetime.now(UTC),
        assigned_waiter_id=payload.assigned_waiter_id,
    )
    db.add(table)
    db.flush()

    record_audit_log(
        db,
        action="tables.create",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"table_number": table.table_number},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def list_tables(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
    floor_id: uuid.UUID | None = None,
    status: TableStatus | None = None,
) -> list[DiningTable]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    _get_branch_verified(db, restaurant_id=restaurant_id, branch_id=branch_id)

    query = (
        select(DiningTable)
        .where(DiningTable.restaurant_id == restaurant_id, DiningTable.branch_id == branch_id)
        .order_by(DiningTable.table_number.asc())
    )
    if floor_id is not None:
        query = query.where(DiningTable.floor_id == floor_id)
    if status is not None:
        query = query.where(DiningTable.status == status)
    return list(db.scalars(query).all())


def update_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableUpdateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot modify table configuration.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )

    updates = payload.model_dump(exclude_unset=True)
    if "floor_id" in updates:
        _validate_floor(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            floor_id=updates["floor_id"],
        )
    if "assigned_waiter_id" in updates:
        _validate_waiter(
            db,
            restaurant_id=restaurant_id,
            waiter_id=updates["assigned_waiter_id"],
        )
    if "table_number" in updates and updates["table_number"] is not None:
        new_num = updates["table_number"].strip().upper()
        dup = db.scalar(
            select(DiningTable.id).where(
                DiningTable.branch_id == branch_id,
                DiningTable.table_number == new_num,
                DiningTable.id != table.id,
            )
        )
        if dup is not None:
            raise AppError(
                message=f"Table '{new_num}' already exists in this branch.",
                status_code=409,
                code="TABLE_NUMBER_EXISTS",
            )
        updates["table_number"] = new_num

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(table, field, value)

    record_audit_log(
        db,
        action="tables.update",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"fields": sorted(updates.keys())},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def rotate_qr_token(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot regenerate QR tokens.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    table.qr_token = _generate_qr_token()
    table.qr_rotated_at = datetime.now(UTC)

    record_audit_log(
        db,
        action="tables.qr_rotated",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def change_table_status(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    new_status: TableStatus,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    old_status = table.status
    table.status = new_status

    record_audit_log(
        db,
        action="tables.status_changed",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"from": old_status.value, "to": new_status.value},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def assign_waiter(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    waiter_id: uuid.UUID | None,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot reassign tables.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    _validate_waiter(db, restaurant_id=restaurant_id, waiter_id=waiter_id)
    table.assigned_waiter_id = waiter_id

    record_audit_log(
        db,
        action="tables.waiter_assigned",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"waiter_id": str(waiter_id) if waiter_id else None},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def open_table_session(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: TableSessionOpenRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> TableSession:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    existing = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    if existing is not None:
        return existing

    session = TableSession(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table.id,
        session_token=_generate_session_token(),
        guest_count=payload.guest_count,
        status="ACTIVE",
        opened_by_user_id=actor.user.id,
        notes=payload.notes,
    )
    db.add(session)
    table.status = TableStatus.OCCUPIED
    db.flush()

    record_audit_log(
        db,
        action="tables.session_opened",
        resource_type="table_session",
        resource_id=session.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"table_number": table.table_number},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(session)
    return session


def close_table_session(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
    )
    now = datetime.now(UTC)
    active_sessions = db.scalars(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    ).all()
    for session in active_sessions:
        session.status = "CLOSED"
        session.closed_at = now
    table.status = TableStatus.CLEANING

    record_audit_log(
        db,
        action="tables.session_closed",
        resource_type="dining_table",
        resource_id=table.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(table)
    return table


def merge_tables(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    primary_table_id: uuid.UUID,
    source_table_ids: list[uuid.UUID],
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot merge tables.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    primary = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=primary_table_id,
    )
    unique_sources = [sid for sid in dict.fromkeys(source_table_ids) if sid != primary.id]
    if not unique_sources:
        raise AppError(
            message="Provide at least one other table to merge.",
            status_code=400,
            code="INVALID_MERGE",
        )
    sources = db.scalars(
        select(DiningTable).where(
            DiningTable.id.in_(unique_sources),
            DiningTable.branch_id == branch_id,
            DiningTable.restaurant_id == restaurant_id,
        )
    ).all()
    if len(sources) != len(unique_sources):
        raise AppError(
            message="One or more source tables were not found in this branch.",
            status_code=400,
            code="INVALID_MERGE",
        )
    for src in sources:
        src.merged_into_table_id = primary.id
        src.status = TableStatus.OCCUPIED

    record_audit_log(
        db,
        action="tables.merged",
        resource_type="dining_table",
        resource_id=primary.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"merged_sources": [str(s.id) for s in sources]},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(primary)
    return primary


def split_merged_tables(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    primary_table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> list[DiningTable]:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot split merged tables.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    primary = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=primary_table_id,
    )
    children = list(
        db.scalars(
            select(DiningTable).where(
                DiningTable.merged_into_table_id == primary.id,
                DiningTable.branch_id == branch_id,
                DiningTable.restaurant_id == restaurant_id,
            )
        ).all()
    )
    for child in children:
        child.merged_into_table_id = None
        child.status = TableStatus.CLEANING

    record_audit_log(
        db,
        action="tables.split",
        resource_type="dining_table",
        resource_id=primary.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"released_count": len(children)},
        ip_address=ip_address,
    )
    db.commit()
    return children


def transfer_table(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    source_table_id: uuid.UUID,
    target_table_id: uuid.UUID,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> DiningTable:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    if source_table_id == target_table_id:
        raise AppError(
            message="Source and target tables must be different.",
            status_code=400,
            code="INVALID_TRANSFER",
        )
    source = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=source_table_id,
    )
    target = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=target_table_id,
    )
    if target.status != TableStatus.AVAILABLE:
        raise AppError(
            message="Target table must be AVAILABLE for transfer.",
            status_code=409,
            code="TARGET_TABLE_UNAVAILABLE",
        )

    active_sessions = db.scalars(
        select(TableSession).where(
            TableSession.table_id == source.id,
            TableSession.status == "ACTIVE",
        )
    ).all()
    for session in active_sessions:
        session.table_id = target.id

    target.status = source.status
    target.assigned_waiter_id = source.assigned_waiter_id
    source.status = TableStatus.CLEANING

    record_audit_log(
        db,
        action="tables.transferred",
        resource_type="dining_table",
        resource_id=target.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"from_table": source.table_number, "to_table": target.table_number},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(target)
    return target


def create_reservation(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ReservationCreateRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> TableReservation:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="Waiters cannot create reservations.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    table = _get_table_verified(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=payload.table_id,
    )
    reservation = TableReservation(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table.id,
        guest_name=payload.guest_name.strip(),
        guest_phone=payload.guest_phone.strip(),
        guest_count=payload.guest_count,
        reserved_for=payload.reserved_for,
        status="CONFIRMED",
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(reservation)
    table.status = TableStatus.RESERVED
    db.flush()

    record_audit_log(
        db,
        action="tables.reservation_created",
        resource_type="table_reservation",
        resource_id=reservation.id,
        restaurant_id=restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(reservation)
    return reservation


def list_reservations(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> list[TableReservation]:
    assert_branch_access(actor, restaurant_id=restaurant_id, branch_id=branch_id)
    return list(
        db.scalars(
            select(TableReservation)
            .where(
                TableReservation.restaurant_id == restaurant_id,
                TableReservation.branch_id == branch_id,
            )
            .order_by(TableReservation.reserved_for.asc())
        ).all()
    )


def get_public_qr_context(db: Session, *, qr_token: str) -> PublicQrTableResponse:
    """Resolve an unguessable QR token without exposing any internal database IDs."""
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.qr_token == qr_token,
            DiningTable.is_active.is_(True),
        )
    )
    if table is None:
        raise AppError(
            message="This QR code is invalid or no longer active.",
            status_code=404,
            code="QR_NOT_FOUND",
        )
    restaurant = db.get(Restaurant, table.restaurant_id)
    branch = db.get(Branch, table.branch_id)
    if restaurant is None or branch is None or not restaurant.is_active or not branch.is_active:
        raise AppError(
            message="This restaurant branch is currently unavailable.",
            status_code=404,
            code="RESTAURANT_UNAVAILABLE",
        )

    active_session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    return PublicQrTableResponse(
        restaurant_name=restaurant.name,
        branch_name=branch.name,
        table_number=table.table_number,
        label=table.label,
        capacity=table.capacity,
        status=table.status,
        accepts_qr_ordering=restaurant.accepts_qr_ordering,
        active_session_token=active_session.session_token if active_session else None,
    )


def start_public_qr_session(
    db: Session,
    *,
    qr_token: str,
    guest_count: int = 1,
) -> PublicQrSessionResponse:
    """Create or return the active table session for an unauthenticated customer QR scan."""
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.qr_token == qr_token,
            DiningTable.is_active.is_(True),
        )
    )
    if table is None:
        raise AppError(
            message="This QR code is invalid or no longer active.",
            status_code=404,
            code="QR_NOT_FOUND",
        )
    restaurant = db.get(Restaurant, table.restaurant_id)
    if restaurant is None or not restaurant.is_active or not restaurant.accepts_qr_ordering:
        raise AppError(
            message="QR ordering is currently unavailable for this restaurant.",
            status_code=403,
            code="QR_ORDERING_DISABLED",
        )

    existing = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    if existing is not None:
        return PublicQrSessionResponse(
            session_token=existing.session_token,
            table_number=table.table_number,
            guest_count=existing.guest_count,
            status=existing.status,
        )

    session = TableSession(
        restaurant_id=table.restaurant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        session_token=_generate_session_token(),
        guest_count=max(1, min(guest_count, 50)),
        status="ACTIVE",
        opened_by_user_id=None,
    )
    db.add(session)
    table.status = TableStatus.OCCUPIED
    db.commit()
    return PublicQrSessionResponse(
        session_token=session.session_token,
        table_number=table.table_number,
        guest_count=session.guest_count,
        status=session.status,
        customer_name=session.customer_name,
        customer_phone=session.customer_phone,
    )


def save_public_qr_guest_info(
    db: Session,
    *,
    qr_token: str,
    customer_name: str,
    customer_phone: str,
) -> PublicQrSessionResponse:
    """Save customer name and WhatsApp number onto the active QR table session."""
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.qr_token == qr_token,
            DiningTable.is_active.is_(True),
        )
    )
    if table is None:
        raise AppError(
            message="This QR code is invalid or no longer active.",
            status_code=404,
            code="QR_NOT_FOUND",
        )
    session = db.scalar(
        select(TableSession).where(
            TableSession.table_id == table.id,
            TableSession.status == "ACTIVE",
        )
    )
    if session is None:
        session = TableSession(
            restaurant_id=table.restaurant_id,
            branch_id=table.branch_id,
            table_id=table.id,
            session_token=_generate_session_token(),
            guest_count=1,
            status="ACTIVE",
            opened_by_user_id=None,
        )
        db.add(session)
        table.status = TableStatus.OCCUPIED

    session.customer_name = customer_name.strip()
    session.customer_phone = "".join(ch for ch in customer_phone if ch.isdigit() or ch == "+")
    if table.status not in {TableStatus.BILL_REQUESTED, TableStatus.PAYMENT_PENDING}:
        table.status = TableStatus.OCCUPIED
    db.commit()
    db.refresh(session)
    return PublicQrSessionResponse(
        session_token=session.session_token,
        table_number=table.table_number,
        guest_count=session.guest_count,
        status=session.status,
        customer_name=session.customer_name,
        customer_phone=session.customer_phone,
    )
