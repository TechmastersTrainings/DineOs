import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.inventory.schemas import (
    Auto86SyncResponse,
    BranchTransferRequest,
    IngredientCreateRequest,
    IngredientResponse,
    InventoryValuationResponse,
    RecipeMappingRequest,
    RecipeMappingResponse,
    StockMovementCreateRequest,
    StockMovementResponse,
)
from app.modules.inventory.service import (
    create_ingredient,
    deduct_stock_for_order,
    get_inventory_valuation,
    list_ingredients,
    list_movements,
    map_recipe_ingredient,
    record_stock_movement,
    sync_menu_availability,
    transfer_stock_between_branches,
)

inventory_router = APIRouter(
    prefix="/restaurants/{restaurant_id}/branches/{branch_id}/inventory",
    tags=["Inventory & Recipes"],
)


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@inventory_router.post(
    "/ingredients",
    response_model=IngredientResponse,
    status_code=201,
    summary="Add ingredient with optional opening stock",
)
def create_ingredient_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: IngredientCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngredientResponse:
    return create_ingredient(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )


@inventory_router.get(
    "/ingredients",
    response_model=list[IngredientResponse],
    summary="List branch ingredients",
)
def list_ingredients_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    low_stock_only: bool = False,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[IngredientResponse]:
    return list_ingredients(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
        low_stock_only=low_stock_only,
    )


@inventory_router.post(
    "/ingredients/{ingredient_id}/movements",
    response_model=IngredientResponse,
    summary="Record stock in/out, wastage, adjustment, or physical count",
)
def record_movement_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    payload: StockMovementCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngredientResponse:
    return record_stock_movement(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        ingredient_id=ingredient_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )


@inventory_router.get(
    "/movements",
    response_model=list[StockMovementResponse],
    summary="List immutable stock movement ledger",
)
def list_movements_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    ingredient_id: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StockMovementResponse]:
    return [
        StockMovementResponse.model_validate(m)
        for m in list_movements(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
            ingredient_id=ingredient_id,
        )
    ]


@inventory_router.post(
    "/recipes",
    response_model=RecipeMappingResponse,
    status_code=201,
    summary="Map ingredient consumption per menu item sold",
)
def map_recipe_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: RecipeMappingRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecipeMappingResponse:
    return RecipeMappingResponse.model_validate(
        map_recipe_ingredient(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@inventory_router.post(
    "/deduct-order/{order_id}",
    summary="Transactionally deduct recipe ingredients for an order",
)
def deduct_order_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    order_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    count = deduct_stock_for_order(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        order_id=order_id,
        actor=current,
    )
    return {"deductions_recorded": count}


@inventory_router.post(
    "/ingredients/{ingredient_id}/transfer",
    response_model=IngredientResponse,
    summary="Transfer stock to another branch in the same restaurant",
)
def transfer_stock_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    ingredient_id: uuid.UUID,
    payload: BranchTransferRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngredientResponse:
    return transfer_stock_between_branches(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        ingredient_id=ingredient_id,
        payload=payload,
        actor=current,
    )


@inventory_router.get(
    "/valuation",
    response_model=InventoryValuationResponse,
    summary="Get inventory valuation and low-stock counts",
)
def valuation_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InventoryValuationResponse:
    return get_inventory_valuation(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )


@inventory_router.post(
    "/sync-availability",
    response_model=Auto86SyncResponse,
    summary="Auto-86 menu items whose recipe stock is exhausted",
)
def sync_availability_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Auto86SyncResponse:
    return sync_menu_availability(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        actor=current,
    )
