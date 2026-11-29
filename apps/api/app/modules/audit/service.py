import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.foundation import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    restaurant_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    metadata: dict | None = None,
) -> None:
    """Append an immutable audit log entry inside the active DB transaction."""
    db.add(
        AuditLog(
            restaurant_id=restaurant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata or {},
        )
    )
