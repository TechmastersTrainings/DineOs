import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SubscriptionStatus = Literal["TRIAL", "ACTIVE", "PAST_DUE", "EXPIRED", "CANCELLED"]
BillingCycle = Literal["MONTHLY", "ANNUAL"]
TicketPriority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]
TicketStatus = Literal["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
PaymentMethod = Literal["UPI", "CARD", "BANK_TRANSFER", "OTHER"]


class PlanCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    monthly_price: Decimal = Field(ge=0)
    annual_price: Decimal = Field(ge=0)
    currency_code: str = Field(default="INR", min_length=3, max_length=3)
    max_branches: int = Field(default=1, ge=1)
    max_users: int = Field(default=10, ge=1)
    trial_days: int = Field(default=14, ge=0, le=90)
    feature_flags: dict[str, bool] = Field(default_factory=dict)


class PlanUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    monthly_price: Decimal | None = Field(default=None, ge=0)
    annual_price: Decimal | None = Field(default=None, ge=0)
    max_branches: int | None = Field(default=None, ge=1)
    max_users: int | None = Field(default=None, ge=1)
    trial_days: int | None = Field(default=None, ge=0, le=90)
    feature_flags: dict[str, bool] | None = None
    is_active: bool | None = None


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    monthly_price: Decimal
    annual_price: Decimal
    currency_code: str
    max_branches: int
    max_users: int
    trial_days: int
    feature_flags: dict[str, bool]
    is_active: bool


class SubscriptionAssignRequest(BaseModel):
    plan_id: uuid.UUID
    status: SubscriptionStatus = "TRIAL"
    billing_cycle: BillingCycle = "MONTHLY"
    auto_renew: bool = True
    custom_max_branches: int | None = Field(default=None, ge=1)
    custom_max_users: int | None = Field(default=None, ge=1)


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    plan_id: uuid.UUID
    status: str
    billing_cycle: str
    trial_ends_at: datetime | None
    current_period_start: datetime
    current_period_end: datetime
    auto_renew: bool
    custom_max_branches: int | None
    custom_max_users: int | None


class SubscriptionRenewRequest(BaseModel):
    days: int = Field(default=30, ge=1, le=366)


class SubscriptionPaymentCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    currency_code: str = Field(default="INR", min_length=3, max_length=3)
    payment_method: PaymentMethod = "UPI"
    transaction_ref: str = Field(min_length=3, max_length=120)
    billing_period_label: str | None = Field(default=None, max_length=40)


class SubscriptionPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subscription_id: uuid.UUID
    restaurant_id: uuid.UUID
    amount: Decimal
    currency_code: str
    payment_method: str
    transaction_ref: str
    status: str
    billing_period_label: str | None
    paid_at: datetime


class RestaurantStatusRequest(BaseModel):
    is_active: bool
    reason: str = Field(min_length=5, max_length=500)


class RestaurantUsageResponse(BaseModel):
    restaurant_id: uuid.UUID
    plan_code: str | None
    subscription_status: str | None
    branches_used: int
    max_branches: int | None
    users_used: int
    max_users: int | None
    tables_count: int
    feature_flags: dict[str, bool]


class PlatformMetricsResponse(BaseModel):
    total_restaurants: int
    active_restaurants: int
    suspended_restaurants: int
    trial_subscriptions: int
    active_subscriptions: int
    expired_subscriptions: int
    mrr: Decimal
    arr: Decimal
    total_platform_revenue: Decimal
    open_support_tickets: int


class SupportTicketCreateRequest(BaseModel):
    subject: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=10, max_length=2000)
    priority: TicketPriority = "NORMAL"


class SupportTicketUpdateRequest(BaseModel):
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    resolution_note: str | None = Field(default=None, max_length=2000)


class SupportTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_number: str
    restaurant_id: uuid.UUID | None
    created_by_user_id: uuid.UUID | None
    subject: str
    description: str
    priority: str
    status: str
    resolution_note: str | None
    resolved_at: datetime | None
    created_at: datetime


class SupportAccessCreateRequest(BaseModel):
    restaurant_id: uuid.UUID
    reason: str = Field(min_length=10, max_length=500)
    ticket_id: uuid.UUID | None = None
    duration_minutes: int = Field(default=30, ge=5, le=60)


class SupportAccessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    admin_user_id: uuid.UUID
    ticket_id: uuid.UUID | None
    reason: str
    status: str
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


class PlatformSettingUpsertRequest(BaseModel):
    value: str = Field(max_length=2000)
    description: str | None = Field(default=None, max_length=255)


class PlatformSettingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    value: str
    description: str | None


class AuditLogItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    resource_type: str
    resource_id: str | None
    restaurant_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    actor_role: str | None
    ip_address: str | None
    created_at: datetime
