import uuid
from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DietaryType, OrderStatus, ServiceRequestType


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    parent_category_id: uuid.UUID | None = None
    sort_order: int = 0


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_category_id: uuid.UUID | None
    name: str
    description: str | None
    sort_order: int
    is_active: bool


class VariantInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price_delta: Decimal = Field(default=Decimal("0.00"))
    is_default: bool = False


class AddonInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: Decimal = Field(default=Decimal("0.00"), ge=0)


class MenuItemCreateRequest(BaseModel):
    category_id: uuid.UUID
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    base_price: Decimal = Field(gt=0)
    dietary_type: DietaryType = DietaryType.VEG
    is_combo: bool = False
    is_available: bool = True
    available_from: time | None = None
    available_until: time | None = None
    sort_order: int = 0
    variants: list[VariantInput] = Field(default_factory=list)
    addons: list[AddonInput] = Field(default_factory=list)


class MenuItemUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    base_price: Decimal | None = Field(default=None, gt=0)
    dietary_type: DietaryType | None = None
    is_available: bool | None = None
    is_combo: bool | None = None
    available_from: time | None = None
    available_until: time | None = None


class VariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price_delta: Decimal
    is_default: bool
    is_available: bool


class AddonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price: Decimal
    is_available: bool


class MenuItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category_id: uuid.UUID
    name: str
    description: str | None
    base_price: Decimal
    dietary_type: DietaryType
    is_available: bool
    is_combo: bool
    available_from: time | None
    available_until: time | None
    sort_order: int
    variants: list[VariantResponse] = Field(default_factory=list)
    addons: list[AddonResponse] = Field(default_factory=list)


class PublicMenuResponse(BaseModel):
    restaurant_name: str
    branch_name: str
    table_number: str
    assigned_waiter_name: str | None = None
    active_session_token: str | None = None
    currency_code: str
    accepts_qr_ordering: bool
    categories: list[CategoryResponse]
    items: list[MenuItemResponse]


class QrOrderItemRequest(BaseModel):
    menu_item_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    addon_ids: list[uuid.UUID] = Field(default_factory=list)
    quantity: int = Field(ge=1, le=50)
    special_instructions: str | None = Field(default=None, max_length=255)


class QrOrderCreateRequest(BaseModel):
    items: list[QrOrderItemRequest] = Field(min_length=1, max_length=50)
    special_instructions: str | None = Field(default=None, max_length=500)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=96)


class OrderItemSummary(BaseModel):
    item_name: str
    variant_name: str | None
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class QrOrderResponse(BaseModel):
    order_number: str
    status: OrderStatus
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    created_at: datetime
    items: list[OrderItemSummary]


class ServiceRequestCreate(BaseModel):
    request_type: ServiceRequestType
    note: str | None = Field(default=None, max_length=255)


class ServiceRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_type: ServiceRequestType
    status: str
    note: str | None
    created_at: datetime


class FeedbackCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rating: int
    comment: str | None
    created_at: datetime


class ScannedMenuItemDraft(BaseModel):
    category: str = Field(default="General", min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=160)
    price: Decimal = Field(gt=0)
    dietary_type: DietaryType = DietaryType.VEG
    description: str | None = Field(default=None, max_length=500)


class MenuPhotoScanResponse(BaseModel):
    items: list[ScannedMenuItemDraft]
    detected_count: int


class MenuBulkImportRequest(BaseModel):
    items: list[ScannedMenuItemDraft] = Field(min_length=1, max_length=200)


class MenuBulkImportResponse(BaseModel):
    categories_created: int
    items_created: int


class QrRecommendRequest(BaseModel):
    preference: str = Field(min_length=2, max_length=240)


class QrRecommendItem(BaseModel):
    item_id: uuid.UUID
    name: str
    price: Decimal
    dietary_type: DietaryType
    reason: str


class QrRecommendResponse(BaseModel):
    summary: str
    recommendations: list[QrRecommendItem]
