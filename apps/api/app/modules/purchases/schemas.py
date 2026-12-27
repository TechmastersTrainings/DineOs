import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupplierCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    contact_person: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    gstin: str | None = Field(default=None, max_length=15)
    address: str | None = Field(default=None, max_length=255)


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    contact_person: str | None
    phone: str | None
    email: str | None
    gstin: str | None
    address: str | None
    is_active: bool


class PurchaseOrderItemInput(BaseModel):
    ingredient_id: uuid.UUID
    quantity_ordered: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(gt=0)


class PurchaseOrderCreateRequest(BaseModel):
    supplier_id: uuid.UUID
    expected_delivery_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)
    items: list[PurchaseOrderItemInput] = Field(min_length=1, max_length=50)


class PurchaseOrderReceiveRequest(BaseModel):
    invoice_number: str | None = Field(default=None, max_length=60)


class PurchasePaymentRequest(BaseModel):
    amount: Decimal = Field(gt=0)


class PurchaseOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ingredient_id: uuid.UUID
    quantity_ordered: Decimal
    quantity_received: Decimal
    unit_cost: Decimal
    line_total: Decimal


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    supplier_id: uuid.UUID
    po_number: str
    status: str
    payment_status: str
    total_amount: Decimal
    paid_amount: Decimal
    expected_delivery_date: date | None
    invoice_number: str | None
    received_at: datetime | None
    items: list[PurchaseOrderItemResponse] = Field(default_factory=list)


class ReorderSuggestionResponse(BaseModel):
    ingredient_id: uuid.UUID
    ingredient_name: str
    unit: str
    current_stock: Decimal
    min_stock_level: Decimal
    suggested_quantity: Decimal
