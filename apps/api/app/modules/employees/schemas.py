import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LeaveDecision = Literal["APPROVED", "REJECTED"]


class ShiftCreateRequest(BaseModel):
    user_id: uuid.UUID
    shift_date: date
    start_time: time
    end_time: time
    role_label: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=255)


class ShiftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    shift_date: date
    start_time: time
    end_time: time
    role_label: str | None
    notes: str | None


class CheckInRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=255)


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    work_date: date
    check_in_at: datetime
    check_out_at: datetime | None
    hours_worked: Decimal
    status: str
    notes: str | None


class LeaveCreateRequest(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self) -> "LeaveCreateRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class LeaveReviewRequest(BaseModel):
    decision: LeaveDecision


class LeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    start_date: date
    end_date: date
    reason: str
    status: str
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None


class EmployeePerformanceResponse(BaseModel):
    user_id: uuid.UUID
    full_name: str
    role: str
    shifts_count: int
    attendance_days: int
    total_hours_worked: Decimal
    orders_assigned: int
