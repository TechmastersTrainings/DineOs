import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_branch_access, get_current_user
from app.models.purchases import PurchaseOrder
from app.modules.purchases.schemas import (
    PurchaseOrderCreateRequest,
    PurchaseOrderReceiveRequest,
    PurchaseOrderResponse,
    PurchasePaymentRequest,
    ReorderSuggestionResponse,
    SupplierCreateRequest,
    SupplierResponse,
)
from app.modules.purchases.service import (
    _ensure_purchase_role,
    approve_purchase_order,
    create_purchase_order,
    create_supplier,
    get_low_stock_suggestions,
    list_suppliers,
    receive_purchase_order_grn,
    record_supplier_payment,
)

suppliers_router = APIRouter(prefix="/restaurants/{restaurant_id}/suppliers", tags=["Suppliers"])
purchases_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/purchases",
    tags=["Purchase Management"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@suppliers_router.post("", response_model=SupplierResponse, status_code=201)
def create_supplier_endpoint(
    restaurant_id: uuid.UUID,
    payload: SupplierCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return SupplierResponse.model_validate(
        create_supplier(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@suppliers_router.get("", response_model=list[SupplierResponse])
def list_suppliers_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SupplierResponse]:
    return [
        SupplierResponse.model_validate(s)
        for s in list_suppliers(db, restaurant_id=restaurant_id, actor=current)
    ]


@purchases_router.post("", response_model=PurchaseOrderResponse, status_code=201)
def create_po_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: PurchaseOrderCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(
        create_purchase_order(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@purchases_router.get("", response_model=list[PurchaseOrderResponse])
def list_pos_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PurchaseOrderResponse]:
    _ensure_purchase_role(current)
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    rows = db.scalars(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.restaurant_id == restaurant_id,
            PurchaseOrder.branch_id == branch_id,
        )
        .options(selectinload(PurchaseOrder.items))
        .order_by(PurchaseOrder.created_at.desc())
    ).all()
    return [PurchaseOrderResponse.model_validate(r) for r in rows]


@purchases_router.post("/{po_id}/approve", response_model=PurchaseOrderResponse)
def approve_po_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(
        approve_purchase_order(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            po_id=po_id,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@purchases_router.post("/{po_id}/receive", response_model=PurchaseOrderResponse)
def receive_grn_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    payload: PurchaseOrderReceiveRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(
        receive_purchase_order_grn(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            po_id=po_id,
            invoice_number=payload.invoice_number,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@purchases_router.post("/{po_id}/pay", response_model=PurchaseOrderResponse)
def pay_po_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    po_id: uuid.UUID,
    payload: PurchasePaymentRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(
        record_supplier_payment(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            po_id=po_id,
            amount=payload.amount,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@purchases_router.get("/suggestions", response_model=list[ReorderSuggestionResponse])
def suggestions_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReorderSuggestionResponse]:
    return get_low_stock_suggestions(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )
