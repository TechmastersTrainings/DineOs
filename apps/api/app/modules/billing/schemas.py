import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

OrderType = Literal["DINE_IN", "TAKEAWAY", "DELIVERY"]
PaymentMethod = Literal["CASH", "UPI", "CARD"]


class InvoiceGenerateRequest(BaseModel):
    order_id: uuid.UUID
    order_type: OrderType = "DINE_IN"
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    coupon_code: str | None = Field(default=None, max_length=40)


class PaymentCreateRequest(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(gt=0)
    transaction_ref: str = Field(min_length=4, max_length=96)
    provider: Literal["MANUAL", "RAZORPAY"] = "MANUAL"


class RefundCreateRequest(BaseModel):
    payment_id: uuid.UUID | None = None
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3, max_length=255)


class CashClosingRequest(BaseModel):
    actual_cash: Decimal = Field(ge=0)
    notes: str | None = Field(default=None, max_length=255)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transaction_ref: str
    method: str
    provider: str
    amount: Decimal
    status: str
    created_at: datetime


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID | None
    amount: Decimal
    reason: str
    created_at: datetime


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    invoice_number: str
    order_type: str
    coupon_code: str | None
    subtotal_amount: Decimal
    discount_amount: Decimal
    service_charge_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    refunded_amount: Decimal
    status: str
    created_at: datetime
    payments: list[PaymentResponse] = Field(default_factory=list)
    refunds: list[RefundResponse] = Field(default_factory=list)


class CashClosingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    expected_cash: Decimal
    actual_cash: Decimal
    discrepancy: Decimal
    notes: str | None
    closed_at: datetime


class ReconciliationSummaryResponse(BaseModel):
    total_invoiced: Decimal
    total_collected: Decimal
    total_refunded: Decimal
    by_method: dict[str, Decimal]
