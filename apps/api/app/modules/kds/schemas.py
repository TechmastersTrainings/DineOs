import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.enums import OrderStatus

KdsStation = Literal["HOT", "COLD", "GRILL", "BAR", "DESSERT", "PACKING"]
ItemPrepStatus = Literal["PENDING", "PREPARING", "READY"]


class KdsItemStatusRequest(BaseModel):
    prep_status: ItemPrepStatus
    station: KdsStation | None = None


class KdsItemResponse(BaseModel):
    id: uuid.UUID
    item_name: str
    variant_name: str | None
    quantity: int
    station: str
    prep_status: str
    special_instructions: str | None


class KdsOrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    source: str
    priority: str
    status: OrderStatus
    created_at: datetime
    prep_started_at: datetime | None
    ready_at: datetime | None
    elapsed_minutes: float
    is_delayed: bool
    special_instructions: str | None
    items: list[KdsItemResponse]


class KdsPerformanceResponse(BaseModel):
    active_queue_count: int
    delayed_order_count: int
    ready_or_completed_count: int
    average_prep_minutes: float
    delay_threshold_minutes: int
    station_counts: dict[str, int]


class KdsSlaCheckResponse(BaseModel):
    delayed_count: int
    alerts_sent: int
    delayed_order_numbers: list[str]
