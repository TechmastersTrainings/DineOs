import uuid

from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access, get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.ws_manager import ws_manager
from app.models.enums import UserRole
from app.models.menu import MenuCategory, MenuItem
from app.models.tables import DiningTable
from app.modules.menu.photo_scanner import analyze_menu_photo
from app.modules.menu.schemas import (
    CategoryCreateRequest,
    CategoryResponse,
    FeedbackCreateRequest,
    FeedbackResponse,
    MenuBulkImportRequest,
    MenuBulkImportResponse,
    MenuItemCreateRequest,
    MenuItemResponse,
    MenuItemUpdateRequest,
    MenuPhotoScanResponse,
    PublicMenuResponse,
    QrOrderCreateRequest,
    QrOrderResponse,
    QrRecommendItem,
    QrRecommendRequest,
    QrRecommendResponse,
    ScannedMenuItemDraft,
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
        await ws_manager.broadcast_event(
            restaurant_id=table.restaurant_id,
            branch_id=table.branch_id,
            event="table.updated",
            payload={"table_id": str(table.id), "status": table.status.value},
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


@public_menu_router.post(
    "/recommend",
    response_model=QrRecommendResponse,
    summary="AI-assisted dish recommendations grounded strictly in the live menu",
)
def public_recommend_endpoint(
    qr_token: str,
    payload: QrRecommendRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> QrRecommendResponse:
    enforce_rate_limit(request, scope="public_qr_recommend", limit=25)
    menu = get_public_menu(db, qr_token=qr_token)
    pref = payload.preference.lower().strip()

    want_veg = "veg" in pref and "non" not in pref and "non-veg" not in pref
    want_nonveg = "non-veg" in pref or "nonveg" in pref or "chicken" in pref or "meat" in pref
    want_jain = "jain" in pref

    import re

    budget_match = re.search(r"(?:under|below|max|<=?)\s*₹?\s*(\d+)", pref)
    max_budget = float(budget_match.group(1)) if budget_match else None

    keywords = [w for w in re.findall(r"[a-z]{3,}", pref) if w not in {"the", "for", "and", "with"}]

    scored: list[tuple[int, MenuItem]] = []
    for item in menu.items:
        price = float(item.base_price)
        diet = item.dietary_type.value
        if want_veg and diet not in {"VEG", "VEGAN", "JAIN"}:
            continue
        if want_nonveg and diet != "NON_VEG":
            continue
        if want_jain and diet != "JAIN":
            continue
        if max_budget is not None and price > max_budget:
            continue

        score = 1
        haystack = f"{item.name} {item.description or ''} {diet}".lower()
        for kw in keywords:
            if kw in haystack:
                score += 3
        scored.append((score, item))

    scored.sort(key=lambda pair: (-pair[0], float(pair[1].base_price)))
    picked = [pair[1] for pair in scored[:4]]
    if not picked:
        picked = list(menu.items[:3])
        summary = "No exact match for that filter — here are popular options from our menu."
    else:
        summary = f'Recommended {len(picked)} dish(es) matching "{payload.preference.strip()}".'

    recs = [
        QrRecommendItem(
            item_id=item.id,
            name=item.name,
            price=item.base_price,
            dietary_type=item.dietary_type,
            reason=(
                f"{item.dietary_type.value.replace('_', ' ').title()} option at ₹{item.base_price}"
            ),
        )
        for item in picked
    ]
    return QrRecommendResponse(summary=summary, recommendations=recs)


@menu_router.post(
    "/scan-photo",
    response_model=MenuPhotoScanResponse,
    summary="Analyze an uploaded menu photo with Gemini Vision to extract dishes and prices",
)
async def scan_menu_photo_endpoint(
    restaurant_id: uuid.UUID,
    file: UploadFile = File(...),
    current: AuthenticatedUser = Depends(get_current_user),
) -> MenuPhotoScanResponse:
    if current.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    assert_restaurant_access(current, restaurant_id)

    raw_bytes = await file.read()
    drafts = await analyze_menu_photo(
        image_bytes=raw_bytes,
        content_type=(file.content_type or "").lower(),
    )
    validated = [ScannedMenuItemDraft.model_validate(d) for d in drafts]
    return MenuPhotoScanResponse(items=validated, detected_count=len(validated))


@menu_router.post(
    "/bulk-import",
    response_model=MenuBulkImportResponse,
    status_code=201,
    summary="Import reviewed dishes from a scanned menu photo atomically",
)
def bulk_import_menu_endpoint(
    restaurant_id: uuid.UUID,
    payload: MenuBulkImportRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MenuBulkImportResponse:
    if current.role not in {UserRole.OWNER, UserRole.MANAGER, UserRole.SUPER_ADMIN}:
        raise AppError(message="Forbidden.", status_code=403, code="FORBIDDEN")
    assert_restaurant_access(current, restaurant_id)

    existing_cats = {
        c.name.lower().strip(): c
        for c in db.scalars(
            select(MenuCategory).where(MenuCategory.restaurant_id == restaurant_id)
        ).all()
    }
    cats_created = 0
    items_created = 0

    for entry in payload.items:
        cat_key = entry.category.lower().strip()
        cat = existing_cats.get(cat_key)
        if cat is None:
            cat = MenuCategory(
                restaurant_id=restaurant_id,
                name=entry.category.strip(),
            )
            db.add(cat)
            db.flush()
            existing_cats[cat_key] = cat
            cats_created += 1

        db.add(
            MenuItem(
                restaurant_id=restaurant_id,
                category_id=cat.id,
                name=entry.name.strip(),
                description=entry.description.strip() if entry.description else None,
                base_price=entry.price,
                dietary_type=entry.dietary_type,
                is_available=True,
                is_combo=False,
            )
        )
        items_created += 1

    record_audit_log(
        db,
        action="menu.bulk_import",
        resource_type="menu",
        resource_id=restaurant_id,
        restaurant_id=restaurant_id,
        actor_user_id=current.user.id,
        actor_role=current.role.value,
        details={"categories_created": cats_created, "items_created": items_created},
        ip_address=_client_ip(request),
    )
    db.commit()
    return MenuBulkImportResponse(
        categories_created=cats_created,
        items_created=items_created,
    )
