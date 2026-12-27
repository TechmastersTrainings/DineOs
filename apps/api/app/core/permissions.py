import uuid
from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.models.auth import User, UserBranchAssignment, UserSession
from app.models.enums import UserRole

# Explicit backend RBAC capability matrix for the four locked portals.
ROLE_PERMISSIONS: dict[UserRole, frozenset[str]] = {
    UserRole.SUPER_ADMIN: frozenset(
        {
            "platform:manage",
            "restaurants:manage",
            "users:create",
            "users:read",
            "users:manage",
            "auth:login_history:all",
            "audit:read:all",
            "sessions:manage:own",
        }
    ),
    UserRole.OWNER: frozenset(
        {
            "restaurant:manage",
            "branches:manage",
            "users:create",
            "users:read",
            "users:manage",
            "finance:read",
            "settings:manage",
            "operations:manage",
            "auth:login_history:tenant",
            "audit:read:tenant",
            "sessions:manage:own",
        }
    ),
    UserRole.MANAGER: frozenset(
        {
            "operations:manage",
            "users:create",
            "users:read",
            "users:manage:waiter",
            "auth:login_history:own",
            "sessions:manage:own",
        }
    ),
    UserRole.WAITER: frozenset(
        {
            "service:operate",
            "auth:login_history:own",
            "sessions:manage:own",
        }
    ),
}


def get_permissions_for_role(role: UserRole) -> list[str]:
    return sorted(ROLE_PERMISSIONS.get(role, frozenset()))


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified server-side identity derived from JWT + active DB user & session."""

    user: User
    role: UserRole
    restaurant_id: uuid.UUID | None
    branch_ids: tuple[uuid.UUID, ...]
    session_id: uuid.UUID
    permissions: frozenset[str]


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(
            message="Authentication required.",
            status_code=401,
            code="AUTHENTICATION_REQUIRED",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise AppError(
            message="Authentication required.",
            status_code=401,
            code="AUTHENTICATION_REQUIRED",
        )
    return token


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    """Validate Bearer JWT, confirm active user & unrevoked session, and load branch scope."""
    token = _extract_bearer_token(authorization)
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AppError(
            message="Invalid or expired access token.",
            status_code=401,
            code="INVALID_TOKEN",
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(
            message="Account is inactive or no longer exists.",
            status_code=401,
            code="ACCOUNT_INACTIVE",
        )

    session = db.get(UserSession, session_id)
    if session is None or session.user_id != user.id or session.revoked_at is not None:
        raise AppError(
            message="Session has been revoked. Please sign in again.",
            status_code=401,
            code="SESSION_REVOKED",
        )

    branch_rows = db.scalars(
        select(UserBranchAssignment.branch_id).where(UserBranchAssignment.user_id == user.id)
    ).all()

    return AuthenticatedUser(
        user=user,
        role=user.role,
        restaurant_id=user.restaurant_id,
        branch_ids=tuple(branch_rows),
        session_id=session.id,
        permissions=ROLE_PERMISSIONS.get(user.role, frozenset()),
    )


def require_roles(*allowed_roles: UserRole) -> Callable[..., AuthenticatedUser]:
    """Dependency enforcing that the authenticated user has one of the allowed roles."""

    def _checker(
        current: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current.role not in allowed_roles:
            raise AppError(
                message="You do not have permission to access this resource.",
                status_code=403,
                code="FORBIDDEN",
            )
        return current

    return _checker


def require_permission(permission: str) -> Callable[..., AuthenticatedUser]:
    """Dependency enforcing an explicit backend capability."""

    def _checker(
        current: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if permission not in current.permissions:
            raise AppError(
                message="You do not have permission to perform this action.",
                status_code=403,
                code="FORBIDDEN",
            )
        return current

    return _checker


def assert_restaurant_access(current: AuthenticatedUser, restaurant_id: uuid.UUID) -> None:
    """Enforce strict tenant isolation. SUPER_ADMIN can access across tenants."""
    if current.role == UserRole.SUPER_ADMIN:
        return
    if current.restaurant_id != restaurant_id:
        raise AppError(
            message="Access to this restaurant's data is forbidden.",
            status_code=403,
            code="TENANT_ISOLATION_VIOLATION",
        )


def assert_branch_access(
    current: AuthenticatedUser,
    *,
    restaurant_id: uuid.UUID,
    branch_id: uuid.UUID,
) -> None:
    """Enforce restaurant and branch-level permissions."""
    assert_restaurant_access(current, restaurant_id)
    if current.role in {UserRole.SUPER_ADMIN, UserRole.OWNER}:
        return
    if branch_id not in current.branch_ids:
        raise AppError(
            message="Access to this branch is forbidden.",
            status_code=403,
            code="BRANCH_ACCESS_DENIED",
        )
