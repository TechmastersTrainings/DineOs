import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.reports.schemas import EodSummaryResponse, SalesReportResponse
from app.modules.reports.service import (
    build_eod_summary,
    build_sales_report,
    export_sales_report_csv,
)

reports_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/reports",
    tags=["Reports & Analytics"],
)


@reports_router.get("/sales", response_model=SalesReportResponse)
def sales_report_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SalesReportResponse:
    return build_sales_report(db, restaurant_id=restaurant_id, actor=current, branch_id=branch_id)


@reports_router.get("/sales/export-csv")
def export_sales_csv_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    csv_text = export_sales_report_csv(
        db,
        restaurant_id=restaurant_id,
        actor=current,
        branch_id=branch_id,
    )
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dineos-sales-report.csv"'},
    )


@reports_router.get("/eod-summary", response_model=EodSummaryResponse)
def eod_summary_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EodSummaryResponse:
    return build_eod_summary(
        db,
        restaurant_id=restaurant_id,
        actor=current,
        branch_id=branch_id,
    )
