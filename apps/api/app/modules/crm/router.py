import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_restaurant_access, get_current_user
from app.models.crm import CustomerComplaint, LoyaltyTransaction
from app.modules.crm.schemas import (
    ComplaintCreateRequest,
    ComplaintResolveRequest,
    ComplaintResponse,
    CustomerConsentRequest,
    CustomerCreateRequest,
    CustomerResponse,
    LoyaltyAdjustRequest,
    LoyaltyTransactionResponse,
)
from app.modules.crm.service import (
    _ensure_crm_role,
    adjust_loyalty_points,
    create_complaint,
    create_customer,
    list_customers,
    resolve_complaint,
    update_marketing_consent,
)

crm_router = APIRouter(prefix="/restaurants/{restaurant_id}/crm", tags=["Customer CRM & Loyalty"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@crm_router.post("/customers", response_model=CustomerResponse, status_code=201)
def create_customer_endpoint(
    restaurant_id: uuid.UUID,
    payload: CustomerCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return create_customer(
        db,
        restaurant_id=restaurant_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )


@crm_router.get("/customers", response_model=list[CustomerResponse])
def list_customers_endpoint(
    restaurant_id: uuid.UUID,
    segment: str | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CustomerResponse]:
    return list_customers(db, restaurant_id=restaurant_id, actor=current, segment=segment)


@crm_router.patch("/customers/{customer_id}/consent", response_model=CustomerResponse)
def consent_endpoint(
    restaurant_id: uuid.UUID,
    customer_id: uuid.UUID,
    payload: CustomerConsentRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return update_marketing_consent(
        db,
        restaurant_id=restaurant_id,
        customer_id=customer_id,
        marketing_consent=payload.marketing_consent,
        actor=current,
    )


@crm_router.post("/customers/{customer_id}/loyalty", response_model=CustomerResponse)
def loyalty_adjust_endpoint(
    restaurant_id: uuid.UUID,
    customer_id: uuid.UUID,
    payload: LoyaltyAdjustRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return adjust_loyalty_points(
        db,
        restaurant_id=restaurant_id,
        customer_id=customer_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )


@crm_router.get(
    "/customers/{customer_id}/loyalty",
    response_model=list[LoyaltyTransactionResponse],
)
def loyalty_history_endpoint(
    restaurant_id: uuid.UUID,
    customer_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LoyaltyTransactionResponse]:
    _ensure_crm_role(current)
    assert_restaurant_access(current, restaurant_id)
    rows = db.scalars(
        select(LoyaltyTransaction)
        .where(
            LoyaltyTransaction.restaurant_id == restaurant_id,
            LoyaltyTransaction.customer_id == customer_id,
        )
        .order_by(LoyaltyTransaction.created_at.desc())
    ).all()
    return [LoyaltyTransactionResponse.model_validate(r) for r in rows]


@crm_router.post("/complaints", response_model=ComplaintResponse, status_code=201)
def create_complaint_endpoint(
    restaurant_id: uuid.UUID,
    payload: ComplaintCreateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ComplaintResponse:
    return ComplaintResponse.model_validate(
        create_complaint(db, restaurant_id=restaurant_id, payload=payload, actor=current)
    )


@crm_router.get("/complaints", response_model=list[ComplaintResponse])
def list_complaints_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ComplaintResponse]:
    _ensure_crm_role(current)
    assert_restaurant_access(current, restaurant_id)
    rows = db.scalars(
        select(CustomerComplaint)
        .where(CustomerComplaint.restaurant_id == restaurant_id)
        .order_by(CustomerComplaint.created_at.desc())
    ).all()
    return [ComplaintResponse.model_validate(r) for r in rows]


@crm_router.post("/complaints/{complaint_id}/resolve", response_model=ComplaintResponse)
def resolve_complaint_endpoint(
    restaurant_id: uuid.UUID,
    complaint_id: uuid.UUID,
    payload: ComplaintResolveRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ComplaintResponse:
    return ComplaintResponse.model_validate(
        resolve_complaint(
            db,
            restaurant_id=restaurant_id,
            complaint_id=complaint_id,
            resolution_note=payload.resolution_note,
            actor=current,
        )
    )
