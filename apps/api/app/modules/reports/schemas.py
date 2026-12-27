import uuid
from decimal import Decimal

from pydantic import BaseModel


class TopItemMetric(BaseModel):
    item_name: str
    quantity_sold: int
    revenue: Decimal


class PeakHourMetric(BaseModel):
    hour: int
    orders_count: int


class BranchComparisonMetric(BaseModel):
    branch_id: uuid.UUID
    branch_name: str
    branch_code: str
    orders_count: int
    revenue: Decimal


class SalesReportResponse(BaseModel):
    total_orders: int
    completed_orders: int
    cancelled_orders: int
    gross_revenue: Decimal
    net_revenue: Decimal
    average_order_value: Decimal
    table_occupancy_percent: float
    total_customers: int
    repeat_customers: int
    best_selling_items: list[TopItemMetric]
    slow_moving_items: list[TopItemMetric]
    peak_hours: list[PeakHourMetric]
    branch_comparison: list[BranchComparisonMetric]
