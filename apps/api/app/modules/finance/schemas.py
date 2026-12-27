import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExpenseCategory = Literal[
    "RENT",
    "ELECTRICITY",
    "SALARIES",
    "PURCHASES",
    "MAINTENANCE",
    "MARKETING",
    "OTHER",
]


class ExpenseCreateRequest(BaseModel):
    category: ExpenseCategory
    title: str = Field(min_length=2, max_length=160)
    amount: Decimal = Field(gt=0)
    expense_date: date
    payment_method: Literal["CASH", "UPI", "CARD", "BANK_TRANSFER"] = "CASH"
    reference: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=500)


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    title: str
    amount: Decimal
    expense_date: date
    payment_method: str
    reference: str | None
    notes: str | None
    created_at: datetime


class FinancialSummaryResponse(BaseModel):
    gross_revenue: Decimal
    discounts_total: Decimal
    refunds_total: Decimal
    net_revenue: Decimal
    tax_cgst: Decimal
    tax_sgst: Decimal
    tax_total: Decimal
    purchase_spend: Decimal
    operating_expenses: Decimal
    expenses_by_category: dict[str, Decimal]
    estimated_gross_profit: Decimal
    estimated_net_profit: Decimal
    payment_breakdown: dict[str, Decimal]
