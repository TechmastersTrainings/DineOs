import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.auth import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | uuid.UUID | None = None,
    restaurant_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    """Append an immutable audit log entry inside the current transaction."""
    entry = AuditLog(
        restaurant_id=restaurant_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details_json=json.dumps(details, ensure_ascii=True) if details else None,
        ip_address=ip_address,
    )
    db.add(entry)
