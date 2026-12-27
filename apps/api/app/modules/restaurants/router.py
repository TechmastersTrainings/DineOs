import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.modules.auth.schemas import MessageResponse
from app.modules.restaurants.schemas import (
    BranchCreateRequest,
    BranchResponse,
    BranchUpdateRequest,
    BusinessHourResponse,
    BusinessHoursUpdateRequest,
    FloorCreateRequest,
    FloorResponse,
    FloorUpdateRequest,
    HolidayCreateRequest,
    HolidayResponse,
    RestaurantCreateRequest,
    RestaurantResponse,
    RestaurantUpdateRequest,
)
from app.modules.restaurants.service import (
    create_branch,
    create_floor,
    create_holiday,
    create_restaurant,
    delete_holiday,
    get_branch,
    get_branch_hours,
    get_restaurant,
    list_branches,
    list_floors,
    list_holidays,
    list_restaurants,
    set_branch_hours,
    set_restaurant_status,
    update_branch,
    update_floor,
    update_restaurant,
)

router = APIRouter(prefix="/restaurants", tags=["Restaurants & Branches"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post(
    "",
    response_model=RestaurantResponse,
    status_code=201,
    summary="Create restaurant (Super Admin)",
)
def create_restaurant_endpoint(
    payload: RestaurantCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantResponse.model_validate(
        create_restaurant(db, payload=payload, actor=current, ip_address=_client_ip(request))
    )


@router.get("", response_model=list[RestaurantResponse], summary="List accessible restaurants")
def list_restaurants_endpoint(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RestaurantResponse]:
    return [RestaurantResponse.model_validate(r) for r in list_restaurants(db, actor=current)]


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantResponse,
    summary="Get restaurant profile and settings",
)
def get_restaurant_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantResponse.model_validate(
        get_restaurant(db, restaurant_id=restaurant_id, actor=current)
    )


@router.patch(
    "/{restaurant_id}",
    response_model=RestaurantResponse,
    summary="Update restaurant profile, GST, tax, or operating settings",
)
def update_restaurant_endpoint(
    restaurant_id: uuid.UUID,
    payload: RestaurantUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantResponse.model_validate(
        update_restaurant(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@router.post(
    "/{restaurant_id}/activate",
    response_model=RestaurantResponse,
    summary="Activate restaurant (Super Admin)",
)
def activate_restaurant_endpoint(
    restaurant_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantResponse.model_validate(
        set_restaurant_status(
            db,
            restaurant_id=restaurant_id,
            is_active=True,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@router.post(
    "/{restaurant_id}/suspend",
    response_model=RestaurantResponse,
    summary="Suspend restaurant (Super Admin)",
)
def suspend_restaurant_endpoint(
    restaurant_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantResponse.model_validate(
        set_restaurant_status(
            db,
            restaurant_id=restaurant_id,
            is_active=False,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


# --- Branches ---


@router.post(
    "/{restaurant_id}/branches",
    response_model=BranchResponse,
    status_code=201,
    summary="Create branch",
)
def create_branch_endpoint(
    restaurant_id: uuid.UUID,
    payload: BranchCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchResponse:
    return BranchResponse.model_validate(
        create_branch(
            db,
            restaurant_id=restaurant_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@router.get(
    "/{restaurant_id}/branches",
    response_model=list[BranchResponse],
    summary="List branches",
)
def list_branches_endpoint(
    restaurant_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BranchResponse]:
    return [
        BranchResponse.model_validate(b)
        for b in list_branches(db, restaurant_id=restaurant_id, actor=current)
    ]


@router.get(
    "/{restaurant_id}/branches/{branch_id}",
    response_model=BranchResponse,
    summary="Get branch details",
)
def get_branch_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchResponse:
    return BranchResponse.model_validate(
        get_branch(db, restaurant_id=restaurant_id, branch_id=branch_id, actor=current)
    )


@router.patch(
    "/{restaurant_id}/branches/{branch_id}",
    response_model=BranchResponse,
    summary="Update branch configuration",
)
def update_branch_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: BranchUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchResponse:
    return BranchResponse.model_validate(
        update_branch(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


# --- Business hours ---


@router.get(
    "/{restaurant_id}/branches/{branch_id}/hours",
    response_model=list[BusinessHourResponse],
    summary="Get branch business hours",
)
def get_hours_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BusinessHourResponse]:
    return [
        BusinessHourResponse.model_validate(h)
        for h in get_branch_hours(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@router.put(
    "/{restaurant_id}/branches/{branch_id}/hours",
    response_model=list[BusinessHourResponse],
    summary="Replace branch business hours",
)
def put_hours_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: BusinessHoursUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BusinessHourResponse]:
    return [
        BusinessHourResponse.model_validate(h)
        for h in set_branch_hours(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    ]


# --- Holidays ---


@router.get(
    "/{restaurant_id}/branches/{branch_id}/holidays",
    response_model=list[HolidayResponse],
    summary="List branch holidays",
)
def list_holidays_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HolidayResponse]:
    return [
        HolidayResponse.model_validate(h)
        for h in list_holidays(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@router.post(
    "/{restaurant_id}/branches/{branch_id}/holidays",
    response_model=HolidayResponse,
    status_code=201,
    summary="Add branch holiday",
)
def create_holiday_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: HolidayCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HolidayResponse:
    return HolidayResponse.model_validate(
        create_holiday(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@router.delete(
    "/{restaurant_id}/branches/{branch_id}/holidays/{holiday_id}",
    response_model=MessageResponse,
    summary="Delete branch holiday",
)
def delete_holiday_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    holiday_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    delete_holiday(
        db,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        holiday_id=holiday_id,
        actor=current,
        ip_address=_client_ip(request),
    )
    return MessageResponse(message="Holiday deleted.")


# --- Floors ---


@router.get(
    "/{restaurant_id}/branches/{branch_id}/floors",
    response_model=list[FloorResponse],
    summary="List branch floors",
)
def list_floors_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FloorResponse]:
    return [
        FloorResponse.model_validate(f)
        for f in list_floors(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            actor=current,
        )
    ]


@router.post(
    "/{restaurant_id}/branches/{branch_id}/floors",
    response_model=FloorResponse,
    status_code=201,
    summary="Create branch floor",
)
def create_floor_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    payload: FloorCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FloorResponse:
    return FloorResponse.model_validate(
        create_floor(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )


@router.patch(
    "/{restaurant_id}/branches/{branch_id}/floors/{floor_id}",
    response_model=FloorResponse,
    summary="Update branch floor",
)
def update_floor_endpoint(
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
    floor_id: uuid.UUID,
    payload: FloorUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FloorResponse:
    return FloorResponse.model_validate(
        update_floor(
            db,
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            floor_id=floor_id,
            payload=payload,
            actor=current,
            ip_address=_client_ip(request),
        )
    )
