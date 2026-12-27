import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TableStatus


class TableCreateRequest(BaseModel):
    table_number: str = Field(min_length=1, max_length=24)
    label: str | None = Field(default=None, max_length=80)
    floor_id: uuid.UUID | None = None
    capacity: int = Field(default=4, ge=1, le=50)
    assigned_waiter_id: uuid.UUID | None = None


class TableUpdateRequest(BaseModel):
    table_number: str | None = Field(default=None, min_length=1, max_length=24)
    label: str | None = Field(default=None, max_length=80)
    floor_id: uuid.UUID | None = None
    capacity: int | None = Field(default=None, ge=1, le=50)
    assigned_waiter_id: uuid.UUID | None = None
    is_active: bool | None = None


class TableStatusUpdateRequest(BaseModel):
    status: TableStatus


class TableAssignWaiterRequest(BaseModel):
    waiter_id: uuid.UUID | None = None


class TableMergeRequest(BaseModel):
    source_table_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)


class TableTransferRequest(BaseModel):
    target_table_id: uuid.UUID


class TableSessionOpenRequest(BaseModel):
    guest_count: int = Field(default=1, ge=1, le=100)
    notes: str | None = Field(default=None, max_length=500)


class TableSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    table_id: uuid.UUID
    session_token: str
    guest_count: int
    status: str
    opened_at: datetime
    closed_at: datetime | None
    notes: str | None


class TableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    branch_id: uuid.UUID
    floor_id: uuid.UUID | None
    table_number: str
    label: str | None
    capacity: int
    status: TableStatus
    qr_token: str
    qr_rotated_at: datetime
    assigned_waiter_id: uuid.UUID | None
    merged_into_table_id: uuid.UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ReservationCreateRequest(BaseModel):
    table_id: uuid.UUID
    guest_name: str = Field(min_length=2, max_length=120)
    guest_phone: str = Field(min_length=6, max_length=32)
    guest_count: int = Field(default=2, ge=1, le=50)
    reserved_for: datetime
    notes: str | None = Field(default=None, max_length=255)


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    table_id: uuid.UUID
    guest_name: str
    guest_phone: str
    guest_count: int
    reserved_for: datetime
    status: str
    notes: str | None


class PublicQrTableResponse(BaseModel):
    """Public table context for QR scanning — strictly excludes internal database IDs."""

    restaurant_name: str
    branch_name: str
    table_number: str
    label: str | None
    capacity: int
    status: TableStatus
    accepts_qr_ordering: bool
    active_session_token: str | None


class PublicQrGuestInfoRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=7, max_length=20)


class PublicQrSessionResponse(BaseModel):
    session_token: str
    table_number: str
    guest_count: int
    status: str
    customer_name: str | None = None
    customer_phone: str | None = None
