import re
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
VALID_TIMEZONES = available_timezones()


def _validate_timezone(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if cleaned not in VALID_TIMEZONES:
        raise ValueError(f"Invalid IANA timezone: '{cleaned}'.")
    return cleaned


def _validate_currency(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", cleaned):
        raise ValueError("Currency code must be a 3-letter ISO 4217 code (e.g. INR, USD).")
    return cleaned


class RestaurantCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    legal_name: str | None = Field(default=None, max_length=200)
    cuisine_type: str | None = Field(default=None, max_length=100)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=32)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str = Field(default="India", max_length=100)
    currency_code: str = Field(default="INR", min_length=3, max_length=3)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)

    @field_validator("currency_code")
    @classmethod
    def check_currency(cls, value: str) -> str:
        result = _validate_currency(value)
        assert result is not None
        return result

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        result = _validate_timezone(value)
        assert result is not None
        return result


class RestaurantUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    legal_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    cuisine_type: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)

    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=32)
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str | None = Field(default=None, max_length=100)

    gst_registered: bool | None = None
    gstin: str | None = Field(default=None, max_length=15)
    gst_state_code: str | None = Field(default=None, max_length=2)

    currency_code: str | None = Field(default=None, max_length=3)
    timezone: str | None = Field(default=None, max_length=64)

    service_charge_enabled: bool | None = None
    service_charge_percent: Decimal | None = Field(default=None, ge=0, le=30)
    service_charge_taxable: bool | None = None

    cgst_percent: Decimal | None = Field(default=None, ge=0, le=28)
    sgst_percent: Decimal | None = Field(default=None, ge=0, le=28)
    igst_percent: Decimal | None = Field(default=None, ge=0, le=28)
    prices_include_tax: bool | None = None

    upi_id: str | None = Field(default=None, max_length=120)
    accepts_qr_ordering: bool | None = None
    accepts_takeaway: bool | None = None
    accepts_delivery: bool | None = None
    auto_accept_orders: bool | None = None
    order_number_prefix: str | None = Field(default=None, min_length=1, max_length=12)

    @field_validator("gstin")
    @classmethod
    def check_gstin(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        cleaned = value.strip().upper()
        if not GSTIN_PATTERN.fullmatch(cleaned):
            raise ValueError("Invalid GSTIN format. Expected 15-character Indian GSTIN.")
        return cleaned

    @field_validator("gst_state_code")
    @classmethod
    def check_state_code(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        cleaned = value.strip()
        if not re.fullmatch(r"[0-9]{2}", cleaned):
            raise ValueError("GST state code must be 2 digits.")
        return cleaned

    @field_validator("currency_code")
    @classmethod
    def check_currency(cls, value: str | None) -> str | None:
        return _validate_currency(value)

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str | None) -> str | None:
        return _validate_timezone(value)


class RestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    legal_name: str | None
    description: str | None
    cuisine_type: str | None
    website: str | None
    contact_email: str | None
    contact_phone: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str
    gst_registered: bool
    gstin: str | None
    gst_state_code: str | None
    currency_code: str
    timezone: str
    service_charge_enabled: bool
    service_charge_percent: Decimal
    service_charge_taxable: bool
    cgst_percent: Decimal
    sgst_percent: Decimal
    igst_percent: Decimal
    prices_include_tax: bool
    upi_id: str | None
    accepts_qr_ordering: bool
    accepts_takeaway: bool
    accepts_delivery: bool
    auto_accept_orders: bool
    order_number_prefix: str
    created_at: datetime
    updated_at: datetime


class BranchCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    code: str = Field(min_length=2, max_length=40)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    timezone_override: str | None = Field(default=None, max_length=64)
    currency_override: str | None = Field(default=None, max_length=3)
    seating_capacity: int = Field(default=0, ge=0, le=5000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper().replace(" ", "_")

    @field_validator("timezone_override")
    @classmethod
    def check_timezone(cls, value: str | None) -> str | None:
        return _validate_timezone(value)

    @field_validator("currency_override")
    @classmethod
    def check_currency(cls, value: str | None) -> str | None:
        return _validate_currency(value)


class BranchUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    is_active: bool | None = None
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    timezone_override: str | None = Field(default=None, max_length=64)
    currency_override: str | None = Field(default=None, max_length=3)
    seating_capacity: int | None = Field(default=None, ge=0, le=5000)

    @field_validator("timezone_override")
    @classmethod
    def check_timezone(cls, value: str | None) -> str | None:
        return _validate_timezone(value)

    @field_validator("currency_override")
    @classmethod
    def check_currency(cls, value: str | None) -> str | None:
        return _validate_currency(value)


class BranchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    name: str
    code: str
    is_active: bool
    phone: str | None
    email: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    timezone_override: str | None
    currency_override: str | None
    seating_capacity: int
    created_at: datetime
    updated_at: datetime


class BusinessHourEntry(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    open_time: time | None = None
    close_time: time | None = None
    is_closed: bool = False

    @model_validator(mode="after")
    def validate_times(self) -> "BusinessHourEntry":
        if not self.is_closed and (self.open_time is None or self.close_time is None):
            raise ValueError("open_time and close_time are required when day is open.")
        return self


class BusinessHoursUpdateRequest(BaseModel):
    hours: list[BusinessHourEntry] = Field(min_length=1, max_length=7)


class BusinessHourResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    day_of_week: int
    open_time: time | None
    close_time: time | None
    is_closed: bool


class HolidayCreateRequest(BaseModel):
    holiday_date: date
    name: str = Field(min_length=2, max_length=120)
    is_closed: bool = True
    open_time: time | None = None
    close_time: time | None = None

    @model_validator(mode="after")
    def validate_times(self) -> "HolidayCreateRequest":
        if not self.is_closed and (self.open_time is None or self.close_time is None):
            raise ValueError("open_time and close_time are required for partial holiday hours.")
        return self


class HolidayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    holiday_date: date
    name: str
    is_closed: bool
    open_time: time | None
    close_time: time | None


class FloorCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    floor_number: int = Field(default=0, ge=-5, le=100)
    seating_capacity: int = Field(default=0, ge=0, le=2000)
    description: str | None = Field(default=None, max_length=255)


class FloorUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    floor_number: int | None = Field(default=None, ge=-5, le=100)
    seating_capacity: int | None = Field(default=None, ge=0, le=2000)
    description: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class FloorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    floor_number: int
    seating_capacity: int
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
