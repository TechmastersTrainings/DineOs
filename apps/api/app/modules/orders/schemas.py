import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OrderStatus, ServiceRequestType

OrderPriority = Literal["NORMAL", "HIGH", "URGENT"]


class StaffOrderItemInput(BaseModel):
    menu_item_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    addon_ids: list[uuid.UUID] = Field(default_factory=list)
    quantity: int = Field(ge=1, le=50)
    special_instructions: str | None = Field(default=None, max_length=255)


class StaffOrderCreateRequest(BaseModel):
    table_id: uuid.UUID | None = None
    priority: OrderPriority = "NORMAL"
    assigned_waiter_id: uuid.UUID | None = None
    special_instructions: str | None = Field(default=None, max_length=500)
    items: list[StaffOrderItemInput] = Field(min_length=1, max_length=50)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=96)


class OrderStatusChangeRequest(BaseModel):
    status: OrderStatus
    reason: str | None = Field(default=None, max_length=255)


class OrderAssignWaiterRequest(BaseModel):
    waiter_id: uuid.UUID | None = None


class OrderTransferRequest(BaseModel):
    target_table_id: uuid.UUID


class OrderItemServeRequest(BaseModel):
    served_quantity: int = Field(ge=1, le=50)


class OrderStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: str | None
    to_status: str
    changed_by_user_id: uuid.UUID | None
    reason: str | None
    created_at: datetime


class StaffOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_name_snapshot: str
    variant_name_snapshot: str | None
    quantity: int
    served_quantity: int
    unit_price: Decimal
    line_total: Decimal
    special_instructions: str | None


class StaffOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    restaurant_id: uuid.UUID
    branch_id: uuid.UUID
    table_id: uuid.UUID | None
    order_number: str
    source: str
    priority: str
    status: OrderStatus
    assigned_waiter_id: uuid.UUID | None
    cancellation_reason: str | None
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    special_instructions: str | None
    created_at: datetime
    updated_at: datetime
    items: list[StaffOrderItemResponse] = Field(default_factory=list)
    status_history: list[OrderStatusHistoryResponse] = Field(default_factory=list)


class BranchServiceRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    table_id: uuid.UUID
    request_type: ServiceRequestType
    status: str
    note: str | None
    created_at: datetime
