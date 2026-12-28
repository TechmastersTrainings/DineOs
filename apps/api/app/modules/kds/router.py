import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.core.ws_manager import ws_manager
from app.modules.kds.schemas import (
    KdsItemStatusRequest,
    KdsOrderResponse,
    KdsPerformanceResponse,
    KdsSlaCheckResponse,
)
from app.modules.kds.service import (
    accept_kds_order,
    check_and_escalate_sla,
    get_kds_performance,
    get_kds_queue,
    mark_all_kds_items_ready,
    update_kds_item_status,
)

kds_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/kds",
    tags=["Kitchen Display System (KDS)"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@kds_router.get("/queue", response_model=list[KdsOrderResponse], summary="Get active KDS queue")
def kds_queue_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    station: str | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KdsOrderResponse]:
    return get_kds_queue(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
        station=station,
    )


@kds_router.post(
    "/orders/{order_id}/accept",
    response_model=KdsOrderResponse,
    summary="Accept incoming order in KDS and start timer",
)
async def kds_accept_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KdsOrderResponse:
    result = accept_kds_order(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.status_changed",
        payload={"order_id": str(result.id), "status": result.status.value},
    )
    return result


@kds_router.post(
    "/orders/{order_id}/items/{item_id}/status",
    response_model=KdsOrderResponse,
    summary="Update item preparation status or station in KDS",
)
async def kds_item_status_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: KdsItemStatusRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KdsOrderResponse:
    result = update_kds_item_status(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        item_id=item_id,
        prep_status=payload.prep_status,
        station=payload.station,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.status_changed",
        payload={"order_id": str(result.id), "status": result.status.value},
    )
    return result


@kds_router.post(
    "/orders/{order_id}/mark-all-ready",
    response_model=KdsOrderResponse,
    summary="Atomically mark all items on a kitchen order READY",
)
async def kds_mark_all_ready_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KdsOrderResponse:
    result = mark_all_kds_items_ready(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.status_changed",
        payload={"order_id": str(result.id), "status": result.status.value},
    )
    return result


@kds_router.get(
    "/performance",
    response_model=KdsPerformanceResponse,
    summary="Get kitchen preparation time and queue performance metrics",
)
def kds_performance_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KdsPerformanceResponse:
    return get_kds_performance(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )


@kds_router.post(
    "/check-sla",
    response_model=KdsSlaCheckResponse,
    summary="Escalate delayed kitchen tickets to Owners and Managers",
)
async def kds_check_sla_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KdsSlaCheckResponse:
    result = check_and_escalate_sla(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )
    if result.alerts_sent > 0:
        await ws_manager.broadcast_event(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            event="kds.sla_alert",
            payload={
                "delayed_count": result.delayed_count,
                "delayed_order_numbers": result.delayed_order_numbers,
            },
        )
    return result
