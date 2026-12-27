import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, assert_branch_access, get_current_user
from app.models.menu import CustomerOrder
from app.models.tenant import Branch, Restaurant
from app.modules.billing.pdf_receipt import generate_invoice_pdf
from app.modules.billing.schemas import (
    CashClosingRequest,
    CashClosingResponse,
    InvoiceGenerateRequest,
    InvoiceResponse,
    PaymentCreateRequest,
    ReconciliationSummaryResponse,
    RefundCreateRequest,
)
from app.modules.billing.service import (
    _ensure_billing_role,
    _load_invoice,
    create_cash_closing,
    generate_invoice,
    get_reconciliation_summary,
    list_invoices,
    record_payment,
    record_refund,
)

billing_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/billing",
    tags=["POS, Billing & Payments"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@billing_router.post(
    "/invoices",
    response_model=InvoiceResponse,
    status_code=201,
    summary="Generate invoice for an order",
)
def generate_invoice_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: InvoiceGenerateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    return InvoiceResponse.model_validate(
        generate_invoice(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@billing_router.get(
    "/invoices",
    response_model=list[InvoiceResponse],
    summary="List branch invoices",
)
def list_invoices_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InvoiceResponse]:
    return [
        InvoiceResponse.model_validate(i)
        for i in list_invoices(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    ]


@billing_router.post(
    "/invoices/{invoice_id}/payments",
    response_model=InvoiceResponse,
    summary="Record payment (supports split payments and duplicate ref protection)",
)
def record_payment_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
    payload: PaymentCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    return InvoiceResponse.model_validate(
        record_payment(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            invoice_id=invoice_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@billing_router.post(
    "/invoices/{invoice_id}/refunds",
    response_model=InvoiceResponse,
    summary="Issue an authorized refund",
)
def record_refund_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
    payload: RefundCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    return InvoiceResponse.model_validate(
        record_refund(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            invoice_id=invoice_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@billing_router.get(
    "/invoices/{invoice_id}/receipt-pdf",
    summary="Download printable PDF receipt",
)
def download_receipt_pdf_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    invoice_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    _ensure_billing_role(current)
    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    invoice = _load_invoice(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        invoice_id=invoice_id,
    )
    order = db.scalar(
        select(CustomerOrder)
        .where(CustomerOrder.id == invoice.order_id)
        .options(selectinload(CustomerOrder.items))
    )
    restaurant = db.get(Restaurant, restaurant_id)
    branch = db.get(Branch, branch_id)
    items = (
        [(i.item_name_snapshot, i.quantity, str(i.line_total)) for i in order.items]
        if order
        else []
    )

    pdf_bytes = generate_invoice_pdf(
        restaurant_name=restaurant.name if restaurant else "DineOS Restaurant",
        branch_name=branch.name if branch else "Main Branch",
        gstin=restaurant.gstin if restaurant else None,
        invoice_number=invoice.invoice_number,
        order_number=order.order_number if order else "",
        order_type=invoice.order_type,
        currency_code=restaurant.currency_code if restaurant else "INR",
        items=items,
        subtotal=str(invoice.subtotal_amount),
        discount=str(invoice.discount_amount),
        service_charge=str(invoice.service_charge_amount),
        cgst=str(invoice.cgst_amount),
        sgst=str(invoice.sgst_amount),
        total=str(invoice.total_amount),
        paid=str(invoice.paid_amount),
        status=invoice.status,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{invoice.invoice_number}.pdf"'},
    )


@billing_router.get(
    "/reconciliation",
    response_model=ReconciliationSummaryResponse,
    summary="Get payment reconciliation summary",
)
def reconciliation_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReconciliationSummaryResponse:
    return get_reconciliation_summary(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )


@billing_router.post(
    "/cash-closing",
    response_model=CashClosingResponse,
    status_code=201,
    summary="Record daily cash closing",
)
def cash_closing_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: CashClosingRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CashClosingResponse:
    return CashClosingResponse.model_validate(
        create_cash_closing(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )
