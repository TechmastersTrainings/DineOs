import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MovementType = Literal[
    "STOCK_IN",
    "STOCK_OUT",
    "WASTAGE",
    "ADJUSTMENT",
    "PHYSICAL_COUNT",
]


class IngredientCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="General", max_length=80)
    unit: str = Field(default="kg", max_length=24)
    opening_stock: Decimal = Field(default=Decimal("0.000"), ge=0)
    min_stock_level: Decimal = Field(default=Decimal("0.000"), ge=0)
    unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    expiry_date: date | None = None


class StockMovementCreateRequest(BaseModel):
    movement_type: MovementType
    quantity: Decimal = Field(gt=0)
    reason: str | None = Field(default=None, max_length=255)


class BranchTransferRequest(BaseModel):
    target_branch_id: uuid.UUID
    quantity: Decimal = Field(gt=0)
    reason: str | None = Field(default=None, max_length=255)


class RecipeMappingRequest(BaseModel):
    menu_item_id: uuid.UUID
    ingredient_id: uuid.UUID
    quantity_per_unit: Decimal = Field(gt=0)


class IngredientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    unit: str
    current_stock: Decimal
    min_stock_level: Decimal
    unit_cost: Decimal
    expiry_date: date | None
    is_active: bool
    is_low_stock: bool = False


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ingredient_id: uuid.UUID
    movement_type: str
    quantity_delta: Decimal
    balance_after: Decimal
    reference_type: str | None
    reference_id: str | None
    reason: str | None
    created_at: datetime


class RecipeMappingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    menu_item_id: uuid.UUID
    ingredient_id: uuid.UUID
    quantity_per_unit: Decimal


class InventoryValuationResponse(BaseModel):
    total_ingredients: int
    low_stock_count: int
    total_stock_value: Decimal


class Auto86SyncResponse(BaseModel):
    disabled_items: list[str]
    enabled_items: list[str]
    notifications_sent: int
