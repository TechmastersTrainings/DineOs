import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CustomerCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=32)
    email: EmailStr | None = None
    birth_date: date | None = None
    marketing_consent: bool = False


class CustomerConsentRequest(BaseModel):
    marketing_consent: bool


class LoyaltyAdjustRequest(BaseModel):
    points_delta: int = Field(ge=-100000, le=100000)
    reason: str = Field(min_length=2, max_length=160)

    @field_validator("points_delta")
    @classmethod
    def check_nonzero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("points_delta cannot be zero.")
        return value


class ComplaintCreateRequest(BaseModel):
    branch_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    subject: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=3, max_length=1500)


class ComplaintResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=3, max_length=500)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone: str
    email: str | None
    birth_date: date | None
    membership_tier: str
    loyalty_points: int
    visit_count: int
    total_spend: Decimal
    referral_code: str
    marketing_consent: bool
    segment: str = "NEW"


class LoyaltyTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    points_delta: int
    balance_after: int
    reason: str
    created_at: datetime


class ComplaintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    branch_id: uuid.UUID | None
    customer_id: uuid.UUID | None
    subject: str
    description: str
    status: str
    resolution_note: str | None
    created_at: datetime
