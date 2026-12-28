import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.orders.schemas import StaffOrderItemInput


class WaiterSummaryResponse(BaseModel):
    assigned_tables_count: int
    available_tables_count: int
    active_orders_count: int
    ready_to_serve_count: int
    open_service_requests_count: int
    completed_or_served_count: int
    average_service_minutes: float


class WaiterAddItemsRequest(BaseModel):
    items: list[StaffOrderItemInput] = Field(min_length=1, max_length=30)


class WaiterBillRequestPayload(BaseModel):
    note: str | None = Field(default=None, max_length=255)


class WaiterOrderAddItemsResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    items_count: int


class WaiterTableBillInfoResponse(BaseModel):
    table_id: uuid.UUID
    table_number: str
    restaurant_name: str
    upi_id: str | None
    customer_name: str | None
    customer_phone: str | None
    unpaid_orders_count: int
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    upi_uri: str | None
    items: list[dict[str, object]]


class WaiterCollectPaymentRequest(BaseModel):
    method: Literal["CASH", "UPI"]
    customer_name: str | None = Field(default=None, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=32)


class WaiterCollectPaymentResponse(BaseModel):
    table_id: uuid.UUID
    table_number: str
    payment_method: str
    amount_collected: Decimal
    orders_settled: int
    customer_name: str | None
    customer_phone: str | None
    receipt_text: str
    whatsapp_url: str | None


class WaiterEditOrderItemInput(BaseModel):
    order_item_id: uuid.UUID | None = None
    menu_item_id: uuid.UUID | None = None
    quantity: int = Field(ge=0, le=99)


class WaiterEditOrderRequest(BaseModel):
    items: list[WaiterEditOrderItemInput] = Field(min_length=1, max_length=50)
    special_instructions: str | None = Field(default=None, max_length=500)


class WaiterOpenTableResponse(BaseModel):
    id: uuid.UUID
    table_number: str
    capacity: int
    status: str
    customer_name: str | None = None
