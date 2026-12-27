import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

NotificationChannel = Literal["IN_APP", "PUSH", "EMAIL", "WHATSAPP", "SMS"]
NotificationPriority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]


class NotificationCreateRequest(BaseModel):
    recipient_user_id: uuid.UUID
    channel: NotificationChannel = "IN_APP"
    priority: NotificationPriority = "NORMAL"
    title: str = Field(min_length=2, max_length=160)
    body: str = Field(min_length=2, max_length=2000)


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    priority: str
    title: str
    body: str
    is_read: bool
    read_at: datetime | None
    delivery_status: str
    retry_count: int
    created_at: datetime


class PreferenceUpdateRequest(BaseModel):
    channel: NotificationChannel
    enabled: bool


class PreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    enabled: bool
