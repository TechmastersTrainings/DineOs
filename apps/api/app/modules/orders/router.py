import uuid

import jwt
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.core.security import decode_access_token
from app.core.ws_manager import ws_manager
from app.models.auth import User, UserBranchAssignment, UserSession
from app.models.enums import OrderStatus, UserRole
from app.modules.orders.schemas import (
    BranchServiceRequestResponse,
    OrderAssignWaiterRequest,
    OrderItemServeRequest,
    OrderStatusChangeRequest,
    OrderTransferRequest,
    StaffOrderCreateRequest,
    StaffOrderResponse,
)
from app.modules.orders.service import (
    _load_order,
    assign_order_waiter,
    create_staff_order,
    list_branch_orders,
    list_service_requests,
    resolve_service_request,
    serve_order_item,
    transfer_order_table,
    transition_order_status,
)

orders_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}",
    tags=["Orders & Real-Time"],
)
ws_router = APIRouter(tags=["Real-Time WebSocket"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@orders_router.post(
    "/orders",
    response_model=StaffOrderResponse,
    status_code=201,
    summary="Create order (staff)",
)
async def create_order_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: StaffOrderCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    order = create_staff_order(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.created",
        payload={"order_id": str(order.id), "order_number": order.order_number},
    )
    return StaffOrderResponse.model_validate(order)


@orders_router.get(
    "/orders",
    response_model=list[StaffOrderResponse],
    summary="List branch orders with history",
)
def list_orders_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    status: OrderStatus | None = None,
    table_id: uuid.UUID | None = None,
    limit: int = 50,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StaffOrderResponse]:
    return [
        StaffOrderResponse.model_validate(o)
        for o in list_branch_orders(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
            status=status,
            table_id=table_id,
            limit=limit,
        )
    ]


@orders_router.get(
    "/orders/{order_id}",
    response_model=StaffOrderResponse,
    summary="Get order details and status history",
)
def get_order_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    from app.core.permissions import assert_branch_access

    assert_branch_access(current, restaurant_id=restaurant_id, branch_id=branch_id)
    return StaffOrderResponse.model_validate(
        _load_order(db, restaurant_id=restaurant_id, branch_id=branch_id, order_id=order_id)
    )


@orders_router.post(
    "/orders/{order_id}/status",
    response_model=StaffOrderResponse,
    summary="Transition order status and append immutable history",
)
async def change_order_status_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: OrderStatusChangeRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    order = transition_order_status(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        next_status=payload.status,
        reason=payload.reason,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.status_changed",
        payload={
            "order_id": str(order.id),
            "order_number": order.order_number,
            "status": order.status.value,
        },
    )
    return StaffOrderResponse.model_validate(order)


@orders_router.post(
    "/orders/{order_id}/assign-waiter",
    response_model=StaffOrderResponse,
    summary="Assign waiter to order",
)
async def assign_order_waiter_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: OrderAssignWaiterRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    order = assign_order_waiter(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        waiter_id=payload.waiter_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.updated",
        payload={"order_id": str(order.id), "order_number": order.order_number},
    )
    return StaffOrderResponse.model_validate(order)


@orders_router.post(
    "/orders/{order_id}/transfer",
    response_model=StaffOrderResponse,
    summary="Transfer order to another table",
)
async def transfer_order_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    payload: OrderTransferRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    order = transfer_order_table(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        target_table_id=payload.target_table_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.transferred",
        payload={"order_id": str(order.id), "order_number": order.order_number},
    )
    return StaffOrderResponse.model_validate(order)


@orders_router.post(
    "/orders/{order_id}/items/{item_id}/serve",
    response_model=StaffOrderResponse,
    summary="Mark item partially or fully served",
)
async def serve_item_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: OrderItemServeRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffOrderResponse:
    order = serve_order_item(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        item_id=item_id,
        served_quantity=payload.served_quantity,
        actor=current,
        ip_address=_client_ip(request),
    )
    await ws_manager.broadcast_event(
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        event="order.updated",
        payload={"order_id": str(order.id), "status": order.status.value},
    )
    return StaffOrderResponse.model_validate(order)


@orders_router.get(
    "/service-requests",
    response_model=list[BranchServiceRequestResponse],
    summary="List open customer service requests",
)
def list_service_requests_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BranchServiceRequestResponse]:
    return [
        BranchServiceRequestResponse.model_validate(r)
        for r in list_service_requests(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@orders_router.post(
    "/service-requests/{request_id}/resolve",
    response_model=BranchServiceRequestResponse,
    summary="Resolve a customer service request",
)
def resolve_service_request_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    request_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchServiceRequestResponse:
    return BranchServiceRequestResponse.model_validate(
        resolve_service_request(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            request_id=request_id,
            actor=current,
        )
    )


@ws_router.websocket("/ws/restaurants/{restaurant_id}/branches/{branch_id}")
async def branch_realtime_ws(
    websocket: WebSocket,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    token: str = Query(...),
) -> None:
    """Authenticated WebSocket channel strictly isolated per restaurant & branch."""
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        await websocket.close(code=1008)
        return

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        session = db.get(UserSession, session_id)
        if user is None or not user.is_active or session is None or session.revoked_at is not None:
            await websocket.close(code=1008)
            return
        if user.role != UserRole.SUPER_ADMIN and user.restaurant_id != restaurant_id:
            await websocket.close(code=1008)
            return
        if user.role in {UserRole.MANAGER, UserRole.WAITER}:
            assigned = db.scalar(
                select(UserBranchAssignment.id).where(
                    UserBranchAssignment.user_id == user.id,
                    UserBranchAssignment.branch_id == branch_id,
                )
            )
            if assigned is None:
                await websocket.close(code=1008)
                return
    finally:
        db.close()

    await ws_manager.connect(websocket, restaurant_id=restaurant_id, branch_id=branch_id)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text('{"event":"pong"}')
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, restaurant_id=restaurant_id, branch_id=branch_id)
