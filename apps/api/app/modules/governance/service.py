from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.foundation import Restaurant, Role, Staff
from app.models.governance import (
    AccountHistory,
    IncidentOccurrence,
    RestaurantActivityLog,
    RestaurantSequence,
    SystemIncident,
)

ROLE_PREFIX_MAP = {
    "OWNER": "OWN",
    "ADMIN": "ADM",
    "MANAGER": "MGR",
    "WAITER": "WAIT",
    "KITCHEN": "KIT",
    "CASHIER": "CASH",
    "ACCOUNTANT": "ACC",
}


def staff_prefix_for_role(role_name: str) -> str:
    return ROLE_PREFIX_MAP.get(role_name.upper(), "STF")


async def next_sequence_code(db: AsyncSession, seq_key: str, prefix: str, width: int = 6) -> str:
    """Allocate a monotonic, never-reused business identifier."""
    seq = (
        await db.execute(select(RestaurantSequence).where(RestaurantSequence.seq_key == seq_key))
    ).scalar_one_or_none()
    if not seq:
        seq = RestaurantSequence(seq_key=seq_key, last_value=0)
        db.add(seq)
        await db.flush()
    seq.last_value += 1
    await db.flush()
    return f"{prefix}-{str(seq.last_value).zfill(width)}"


async def record_account_history(
    db: AsyncSession,
    *,
    restaurant_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    user_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    event_type: str,
    previous_value: dict | None = None,
    new_value: dict | None = None,
) -> None:
    db.add(
        AccountHistory(
            restaurant_id=restaurant_id,
            staff_id=staff_id,
            user_id=user_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            previous_value=previous_value,
            new_value=new_value,
        )
    )


async def record_restaurant_activity(
    db: AsyncSession,
    *,
    restaurant_id: uuid.UUID,
    category: str,
    description: str,
    severity: str = "INFO",
    actor_account_ref: str | None = None,
    related_ref: str | None = None,
    resolution_status: str | None = None,
    metadata: dict | None = None,
) -> RestaurantActivityLog:
    event_code = await next_sequence_code(db, "ACTIVITY_EVENT", "EVT", width=6)
    entry = RestaurantActivityLog(
        event_code=event_code,
        restaurant_id=restaurant_id,
        category=category,
        severity=severity,
        description=description,
        actor_account_ref=actor_account_ref,
        related_ref=related_ref,
        resolution_status=resolution_status,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry


async def report_system_incident(
    db: AsyncSession,
    *,
    restaurant_id: uuid.UUID | None,
    affected_module: str,
    error_category: str,
    description: str,
    severity: str = "HIGH",
    affected_user_id: uuid.UUID | None = None,
    request_path: str | None = None,
    status_code: int | None = None,
    detail: str | None = None,
    diagnostic_ref: str | None = None,
) -> SystemIncident:
    """Group repeated failures into one open incident while preserving each occurrence."""
    now = datetime.now(UTC)
    fingerprint = f"{restaurant_id or 'PLATFORM'}:{affected_module}:{error_category}"
    incident = (
        await db.execute(
            select(SystemIncident).where(
                SystemIncident.fingerprint == fingerprint,
                SystemIncident.status.notin_(["RESOLVED", "CLOSED"]),
            )
        )
    ).scalar_one_or_none()

    if incident:
        incident.frequency += 1
        incident.last_seen_at = now
        if severity == "CRITICAL":
            incident.severity = "CRITICAL"
    else:
        incident_code = await next_sequence_code(db, "SYSTEM_INCIDENT", "INC", width=6)
        incident = SystemIncident(
            incident_code=incident_code,
            restaurant_id=restaurant_id,
            affected_module=affected_module,
            affected_user_id=affected_user_id,
            error_category=error_category,
            fingerprint=fingerprint,
            description=description,
            severity=severity,
            status="DETECTED",
            frequency=1,
            diagnostic_ref=diagnostic_ref,
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(incident)
        await db.flush()

        if restaurant_id:
            await record_restaurant_activity(
                db,
                restaurant_id=restaurant_id,
                category="TECHNICAL",
                severity=severity,
                description=f"[{affected_module}] {description}",
                related_ref=incident.incident_code,
                resolution_status="DETECTED",
            )

    db.add(
        IncidentOccurrence(
            incident_id=incident.id,
            restaurant_id=restaurant_id,
            user_id=affected_user_id,
            request_path=request_path,
            status_code=status_code,
            detail=detail,
        )
    )
    return incident


async def backfill_existing_codes(db: AsyncSession) -> None:
    """Ensure any pre-existing restaurants and staff receive permanent business IDs."""
    restaurants = (
        await db.execute(
            select(Restaurant)
            .where(Restaurant.restaurant_code.is_(None))
            .order_by(Restaurant.created_at.asc())
        )
    ).scalars().all()
    for rest in restaurants:
        rest.restaurant_code = await next_sequence_code(db, "RESTAURANT", "DINE-REST", width=6)

    staff_rows = (
        await db.execute(
            select(Staff, Role)
            .join(Role, Staff.role_id == Role.id)
            .where(Staff.staff_code.is_(None))
            .order_by(Staff.created_at.asc())
        )
    ).all()
    for staff, role in staff_rows:
        prefix = staff_prefix_for_role(role.name)
        staff.staff_code = await next_sequence_code(db, f"STAFF:{staff.restaurant_id}:{prefix}", prefix, width=4)

    if restaurants or staff_rows:
        await db.commit()
