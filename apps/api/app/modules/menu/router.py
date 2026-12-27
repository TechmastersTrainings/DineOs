import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.ws_manager import ws_manager
from app.models.tables import DiningTable
from app.modules.menu.schemas import (
    CategoryCreateRequest,
    CategoryResponse,
    FeedbackCreateRequest,
    FeedbackResponse,
    MenuItemCreateRequest,
    MenuItemResponse,
    MenuItemUpdateRequest,
    PublicMenuResponse,
    QrOrderCreateRequest,
    QrOrderResponse,
    ServiceRequestCreate,
    ServiceRequestResponse,
)
from app.modules.menu.service import (
    create_category,
    create_menu_item,
    create_service_request,
    get_public_menu,
    list_categories,
    list_menu_items,
    list_public_qr_orders,
    place_public_qr_order,
    submit_customer_feedback,
    update_menu_item,
)

menu_router = APIRouter(prefix="/restaurants/{restaurant_id}/menu", tags=["Menu Management"])
public_menu_router = APIRouter(prefix="/qr/{qr_token}", tags=["Public QR Ordering"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@menu_router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=201,
    summary="Create menu category or subcategory",
)
def create_category_endpoint(
    restaurant_id: uuid.UUID,
    payload: CategoryCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return CategoryResponse.model_validate(
        create_category(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@menu_router.get(
    "/categories",
    response_model=list[CategoryResponse],
    summary="List menu categories",
)
def list_categories_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    return [
        CategoryResponse.model_validate(c)
        for c in list_categories(db, restaurant_id=restaurant_id, actor=current)
    ]


@menu_router.post(
    "/items",
    response_model=MenuItemResponse,
    status_code=201,
    summary="Create menu item with optional variants and add-ons",
)
def create_item_endpoint(
    restaurant_id: uuid.UUID,
    payload: MenuItemCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MenuItemResponse:
    return MenuItemResponse.model_validate(
        create_menu_item(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@menu_router.get("/items", response_model=list[MenuItemResponse], summary="List menu items")
def list_items_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MenuItemResponse]:
    return [
        MenuItemResponse.model_validate(i)
        for i in list_menu_items(db, restaurant_id=restaurant_id, actor=current)
    ]


@menu_router.patch(
    "/items/{item_id}",
    response_model=MenuItemResponse,
    summary="Update menu item or availability",
)
def update_item_endpoint(
    restaurant_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: MenuItemUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MenuItemResponse:
    return MenuItemResponse.model_validate(
        update_menu_item(
            db,
            restaurant_id=restaurant_id,
            item_id=item_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


# --- Public QR Menu, Cart Order Placement, Service Requests & Feedback ---


@public_menu_router.get("/menu", response_model=PublicMenuResponse, summary="Get public QR menu")
def public_menu_endpoint(
    qr_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicMenuResponse:
    enforce_rate_limit(request, scope="public_qr_menu", limit=120)
    return get_public_menu(db, qr_token=qr_token)


@public_menu_router.post(
    "/orders",
    response_model=QrOrderResponse,
    status_code=201,
    summary="Place order for current QR table session",
)
async def public_place_order_endpoint(
    qr_token: str,
    payload: QrOrderCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> QrOrderResponse:
    enforce_rate_limit(request, scope="public_qr_order", limit=30)
    order = place_public_qr_order(db, qr_token=qr_token, payload=payload)
    table = db.scalar(select(DiningTable).where(DiningTable.qr_token == qr_token))
    if table is not None:
        await ws_manager.broadcast_event(
            restaurant_id=table.restaurant_id,
            branch_id=table.branch_id,
            event="order.created",
            payload={"order_number": order.order_number, "source": "QR"},
        )
    return order


@public_menu_router.get(
    "/orders",
    response_model=list[QrOrderResponse],
    summary="Track orders for the current QR table session",
)
def public_list_orders_endpoint(
    qr_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> list[QrOrderResponse]:
    enforce_rate_limit(request, scope="public_qr_orders_list", limit=60)
    return list_public_qr_orders(db, qr_token=qr_token)


@public_menu_router.post(
    "/service-requests",
    response_model=ServiceRequestResponse,
    status_code=201,
    summary="Request waiter, water, or bill",
)
async def public_service_request_endpoint(
    qr_token: str,
    payload: ServiceRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> ServiceRequestResponse:
    enforce_rate_limit(request, scope="public_qr_service", limit=20)
    req = create_service_request(db, qr_token=qr_token, payload=payload)
    await ws_manager.broadcast_event(
        restaurant_id=req.restaurant_id,
        branch_id=req.branch_id,
        event="service_request.created",
        payload={"request_id": str(req.id), "request_type": req.request_type.value},
    )
    return ServiceRequestResponse.model_validate(req)


@public_menu_router.post(
    "/feedback",
    response_model=FeedbackResponse,
    status_code=201,
    summary="Submit customer dining feedback",
)
def public_feedback_endpoint(
    qr_token: str,
    payload: FeedbackCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    enforce_rate_limit(request, scope="public_qr_feedback", limit=15)
    return FeedbackResponse.model_validate(
        submit_customer_feedback(db, qr_token=qr_token, payload=payload)
    )
