import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, get_current_user
from app.models.auth import User
from app.models.enums import UserRole
from app.models.notifications import NotificationPreference, NotificationRecord
from app.modules.notifications.schemas import (
    NotificationCreateRequest,
    NotificationResponse,
    PreferenceResponse,
    PreferenceUpdateRequest,
)

notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])


@notifications_router.post("", response_model=NotificationResponse, status_code=201)
def send_notification_endpoint(
    payload: NotificationCreateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    if current.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    recipient = db.get(User, payload.recipient_user_id)
    if recipient is None:
        raise AppError(message="Recipient not found.", status_code=404)
    if current.role != UserRole.SUPER_ADMIN and recipient.restaurant_id != current.restaurant_id:
        raise AppError(message="Tenant isolation violation.", status_code=403)

    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == recipient.id,
            NotificationPreference.channel == payload.channel,
        )
    )
    status = "SKIPPED_OPT_OUT" if (pref is not None and not pref.enabled) else "DELIVERED"

    record = NotificationRecord(
        restaurant_id=recipient.restaurant_id,
        recipient_user_id=recipient.id,
        channel=payload.channel,
        priority=payload.priority,
        title=payload.title.strip(),
        body=payload.body.strip(),
        delivery_status=status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return NotificationResponse.model_validate(record)


@notifications_router.get("", response_model=list[NotificationResponse])
def list_my_notifications_endpoint(
    unread_only: bool = False,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    query = (
        select(NotificationRecord)
        .where(NotificationRecord.recipient_user_id == current.user.id)
        .order_by(NotificationRecord.created_at.desc())
        .limit(100)
    )
    if unread_only:
        query = query.where(NotificationRecord.is_read.is_(False))
    rows = db.scalars(query).all()
    return [NotificationResponse.model_validate(r) for r in rows]


@notifications_router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_read_endpoint(
    notification_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    record = db.scalar(
        select(NotificationRecord).where(
            NotificationRecord.id == notification_id,
            NotificationRecord.recipient_user_id == current.user.id,
        )
    )
    if record is None:
        raise AppError(message="Notification not found.", status_code=404)
    record.is_read = True
    record.read_at = datetime.now(UTC)
    db.commit()
    db.refresh(record)
    return NotificationResponse.model_validate(record)


@notifications_router.get("/preferences", response_model=list[PreferenceResponse])
def list_preferences_endpoint(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PreferenceResponse]:
    rows = db.scalars(
        select(NotificationPreference).where(NotificationPreference.user_id == current.user.id)
    ).all()
    return [PreferenceResponse.model_validate(r) for r in rows]


@notifications_router.put("/preferences", response_model=PreferenceResponse)
def update_preference_endpoint(
    payload: PreferenceUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PreferenceResponse:
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current.user.id,
            NotificationPreference.channel == payload.channel,
        )
    )
    if pref is None:
        pref = NotificationPreference(
            user_id=current.user.id,
            channel=payload.channel,
            enabled=payload.enabled,
        )
        db.add(pref)
    else:
        pref.enabled = payload.enabled
    db.commit()
    db.refresh(pref)
    return PreferenceResponse.model_validate(pref)
