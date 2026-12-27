import uuid
from datetime import date

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.finance.schemas import (
    ExpenseCreateRequest,
    ExpenseResponse,
    FinancialSummaryResponse,
)
from app.modules.finance.service import (
    get_financial_summary,
    list_expenses,
    record_expense,
)

finance_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/finance",
    tags=["Finance & Expenses"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@finance_router.post("/expenses", response_model=ExpenseResponse, status_code=201)
def record_expense_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: ExpenseCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseResponse:
    return ExpenseResponse.model_validate(
        record_expense(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@finance_router.get("/expenses", response_model=list[ExpenseResponse])
def list_expenses_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ExpenseResponse]:
    return [
        ExpenseResponse.model_validate(e)
        for e in list_expenses(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
            start_date=start_date,
            end_date=end_date,
        )
    ]


@finance_router.get("/summary", response_model=FinancialSummaryResponse)
def financial_summary_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FinancialSummaryResponse:
    return get_financial_summary(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )
