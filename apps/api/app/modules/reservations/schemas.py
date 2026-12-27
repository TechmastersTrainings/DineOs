import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ReservationStatus = Literal["PENDING", "CONFIRMED", "SEATED", "CANCELLED", "NO_SHOW", "WAITLIST"]


class StaffReservationCreateRequest(BaseModel):
    table_id: uuid.UUID
    guest_name: str = Field(min_length=2, max_length=120)
    guest_phone: str = Field(min_length=6, max_length=32)
    guest_count: int = Field(default=2, ge=1, le=50)
    reserved_for: datetime
    deposit_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_waitlist: bool = False
    notes: str | None = Field(default=None, max_length=255)


class ReservationStatusUpdateRequest(BaseModel):
    status: ReservationStatus


class PublicReservationRequest(BaseModel):
    guest_name: str = Field(min_length=2, max_length=120)
    guest_phone: str = Field(min_length=6, max_length=32)
    guest_count: int = Field(default=2, ge=1, le=20)
    reserved_for: datetime
    notes: str | None = Field(default=None, max_length=255)
    consent_accepted: bool


class ReservationDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    table_id: uuid.UUID
    guest_name: str
    guest_phone: str
    guest_count: int
    reserved_for: datetime
    status: str
    confirmation_code: str | None
    deposit_amount: Decimal
    is_waitlist: bool
    notes: str | None


class PublicReservationResponse(BaseModel):
    confirmation_code: str
    status: str
    table_number: str
    reserved_for: datetime
    guest_count: int
