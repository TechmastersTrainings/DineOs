import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.core.ws_manager import ws_manager
from app.modules.orders.schemas import BranchServiceRequestResponse
from app.modules.tables.schemas import TableResponse
from app.modules.waiter.schemas import (
    WaiterAddItemsRequest,
    WaiterBillRequestPayload,
    WaiterCollectPaymentRequest,
    WaiterCollectPaymentResponse,
    WaiterEditOrderRequest,
    WaiterOpenTableResponse,
    WaiterOrderAddItemsResponse,
    WaiterSummaryResponse,
    WaiterTableBillInfoResponse,
)
from app.modules.waiter.service import (
    add_items_to_existing_order,
    build_table_upi_qr_png,
    claim_table,
    collect_table_payment,
    edit_order_items,
    free_table,
    get_my_tables,
    get_open_tables,
    get_table_bill_info,
    get_waiter_summary,
    request_table_bill,
)

waiter_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/waiter",
    tags=["Waiter Operations"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@waiter_router.get(
    "/summary",
    response_model=WaiterSummaryResponse,
    summary="Get waiter daily activity summary",
)
def waiter_summary_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WaiterSummaryResponse:
    return get_waiter_summary(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)


@waiter_router.get(
    "/my-tables",
    response_model=list[TableResponse],
    summary="List tables assigned to the signed-in waiter",
)
def waiter_my_tables_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TableResponse]:
    return [
        TableResponse.model_validate(t)
        for t in get_my_tables(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    ]


@waiter_router.get(
    "/open-tables",
    response_model=list[WaiterOpenTableResponse],
    summary="List unassigned active tables available to claim",
)
def waiter_open_tables_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WaiterOpenTableResponse]:
    return get_open_tables(
        db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current
    )


@waiter_router.post(
    "/tables/{table_id}/claim",
    response_model=TableResponse,
    summary="Atomically claim an unassigned table for the signed-in waiter",
)
async def waiter_claim_table_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    table = claim_table(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="table.claimed",
        payload={
            "table_id": str(table.id),
            "table_number": table.table_number,
            "assigned_waiter_id": str(current.user.id),
            "assigned_waiter_name": current.user.full_name,
        },
    )
    return TableResponse.model_validate(table)


@waiter_router.post(
    "/orders/{order_id}/add-items",
    response_model=WaiterOrderAddItemsResponse,
    summary="Add items to an existing open order",
)
async def waiter_add_items_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: WaiterAddItemsRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WaiterOrderAddItemsResponse:
    result = add_items_to_existing_order(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.updated",
        payload={"order_id": str(result.order_id), "order_number": result.order_number},
    )
    return result


@waiter_router.post(
    "/tables/{table_id}/request-bill",
    response_model=BranchServiceRequestResponse,
    status_code=201,
    summary="Request bill for a table",
)
async def waiter_request_bill_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: WaiterBillRequestPayload,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchServiceRequestResponse:
    req = request_table_bill(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        note=payload.note,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="service_request.created",
        payload={"request_id": str(req.id), "request_type": "BILL"},
    )
    return BranchServiceRequestResponse.model_validate(req)


@waiter_router.get(
    "/tables/{table_id}/bill-info",
    response_model=WaiterTableBillInfoResponse,
    summary="Get pending bill total, customer contact, and UPI URI for a table",
)
def waiter_table_bill_info_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WaiterTableBillInfoResponse:
    return get_table_bill_info(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        actor=current,
    )


@waiter_router.get(
    "/tables/{table_id}/upi-qr.png",
    summary="Generate scannable UPI payment QR image for table bill",
)
def waiter_table_upi_qr_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    png_bytes = build_table_upi_qr_png(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        actor=current,
    )
    return Response(content=png_bytes, media_type="image/png")


@waiter_router.post(
    "/tables/{table_id}/collect-payment",
    response_model=WaiterCollectPaymentResponse,
    summary="Mark table payment received (Cash/UPI) and build WhatsApp receipt link",
)
async def waiter_collect_payment_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    payload: WaiterCollectPaymentRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WaiterCollectPaymentResponse:
    result = collect_table_payment(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        method=payload.method,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.updated",
        payload={"table_id": str(table_id), "status": "PAID"},
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="table.updated",
        payload={"table_id": str(table_id), "status": "AVAILABLE"},
    )
    return result


@waiter_router.post(
    "/tables/{table_id}/free",
    response_model=TableResponse,
    summary="Close active session and mark table FREE / AVAILABLE",
)
async def waiter_free_table_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    table_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TableResponse:
    table = free_table(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_id=table_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="table.updated",
        payload={"table_id": str(table.id), "status": "AVAILABLE"},
    )
    return TableResponse.model_validate(table)


@waiter_router.patch(
    "/orders/{order_id}/items",
    response_model=WaiterOrderAddItemsResponse,
    summary="Edit item quantities, remove items, or add dishes on an open order",
)
async def waiter_edit_order_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: WaiterEditOrderRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WaiterOrderAddItemsResponse:
    result = edit_order_items(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        items=payload.items,
        special_instructions=payload.special_instructions,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.updated",
        payload={"order_id": str(result.order_id), "order_number": result.order_number},
    )
    return result
