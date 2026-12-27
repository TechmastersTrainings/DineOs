import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthenticatedUser, get_current_user
from app.models.enums import UserRole
from app.modules.auth.schemas import UserProfileResponse
from app.modules.users.schemas import CreateUserRequest, UpdateUserRequest
from app.modules.users.service import (
    create_user,
    get_user_by_id,
    list_users,
    set_user_active_status,
    update_user,
)

router = APIRouter(prefix="/users", tags=["Users & Access Control"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("", response_model=UserProfileResponse, status_code=201, summary="Create user")
def create_user_endpoint(
    payload: CreateUserRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return create_user(db, payload=payload, actor=current, ip_address=_client_ip(request))


@router.get("", response_model=list[UserProfileResponse], summary="List scoped users")
def list_users_endpoint(
    restaurant_id: uuid.UUID | None = None,
    role: UserRole | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserProfileResponse]:
    return list_users(db, actor=current, restaurant_id=restaurant_id, role=role)


@router.get("/{user_id}", response_model=UserProfileResponse, summary="Get user details")
def get_user_endpoint(
    user_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return get_user_by_id(db, user_id=user_id, actor=current)


@router.patch("/{user_id}", response_model=UserProfileResponse, summary="Update user")
def update_user_endpoint(
    user_id: uuid.UUID,
    payload: UpdateUserRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return update_user(
        db,
        user_id=user_id,
        payload=payload,
        actor=current,
        ip_address=_client_ip(request),
    )


@router.post(
    "/{user_id}/activate",
    response_model=UserProfileResponse,
    summary="Activate user account",
)
def activate_user_endpoint(
    user_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return set_user_active_status(
        db,
        user_id=user_id,
        is_active=True,
        actor=current,
        ip_address=_client_ip(request),
    )


@router.post(
    "/{user_id}/suspend",
    response_model=UserProfileResponse,
    summary="Suspend user account and revoke sessions",
)
def suspend_user_endpoint(
    user_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return set_user_active_status(
        db,
        user_id=user_id,
        is_active=False,
        actor=current,
        ip_address=_client_ip(request),
    )
