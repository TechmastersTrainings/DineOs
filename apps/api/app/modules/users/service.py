import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, assert_restaurant_access
from app.core.security import hash_password
from app.models.auth import User, UserBranchAssignment
from app.models.enums import UserRole
from app.models.tenant import Branch, Restaurant
from app.modules.auth.schemas import UserProfileResponse
from app.modules.auth.service import build_user_profile, revoke_all_user_sessions
from app.modules.users.schemas import CreateUserRequest, UpdateUserRequest

# Strict creation hierarchy: role -> roles it is allowed to create.
ALLOWED_CREATE_ROLES: dict[UserRole, frozenset[UserRole]] = {
    UserRole.SUPER_ADMIN: frozenset(
        {UserRole.SUPER_ADMIN, UserRole.OWNER, UserRole.MANAGER, UserRole.WAITER}
    ),
    UserRole.OWNER: frozenset({UserRole.MANAGER, UserRole.WAITER}),
    UserRole.MANAGER: frozenset({UserRole.WAITER}),
    UserRole.WAITER: frozenset(),
}


def _validate_branches_in_restaurant(
    db: Session,
    *,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID],
    actor: AuthenticatedUser,
) -> list[uuid.UUID]:
    unique_ids = list(dict.fromkeys(branch_ids))
    if not unique_ids:
        return []

    branches = db.scalars(
        select(Branch).where(Branch.id.in_(unique_ids), Branch.restaurant_id == restaurant_id)
    ).all()
    if len(branches) != len(unique_ids):
        raise AppError(
            message="One or more branches do not belong to the target restaurant.",
            status_code=400,
            code="INVALID_BRANCH_ASSIGNMENT",
        )

    if actor.role == UserRole.MANAGER:
        unauthorized = [bid for bid in unique_ids if bid not in actor.branch_ids]
        if unauthorized:
            raise AppError(
                message="Managers can only assign staff to their own authorized branches.",
                status_code=403,
                code="BRANCH_ACCESS_DENIED",
            )
    return unique_ids


def _replace_branch_assignments(
    db: Session,
    *,
    user_id: uuid.UUID,
    restaurant_id: uuid.UUID,
    branch_ids: list[uuid.UUID],
) -> None:
    db.execute(delete(UserBranchAssignment).where(UserBranchAssignment.user_id == user_id))
    for bid in branch_ids:
        db.add(
            UserBranchAssignment(
                user_id=user_id,
                branch_id=bid,
                restaurant_id=restaurant_id,
            )
        )


def create_user(
    db: Session,
    *,
    payload: CreateUserRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> UserProfileResponse:
    allowed_targets = ALLOWED_CREATE_ROLES.get(actor.role, frozenset())
    if payload.role not in allowed_targets:
        raise AppError(
            message="You do not have permission to assign this role.",
            status_code=403,
            code="ROLE_HIERARCHY_VIOLATION",
        )

    if payload.role == UserRole.SUPER_ADMIN:
        target_restaurant_id: uuid.UUID | None = None
    elif actor.role == UserRole.SUPER_ADMIN:
        if payload.restaurant_id is None:
            raise AppError(
                message="A restaurant_id is required for non-admin users.",
                status_code=400,
                code="RESTAURANT_REQUIRED",
            )
        restaurant = db.get(Restaurant, payload.restaurant_id)
        if restaurant is None:
            raise AppError(
                message="Target restaurant not found.",
                status_code=404,
                code="RESTAURANT_NOT_FOUND",
            )
        target_restaurant_id = restaurant.id
    else:
        target_restaurant_id = actor.restaurant_id

    normalized_email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppError(
            message="An account with this email already exists.",
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
        )

    validated_branches: list[uuid.UUID] = []
    if target_restaurant_id is not None:
        if payload.branch_ids:
            validated_branches = _validate_branches_in_restaurant(
                db,
                restaurant_id=target_restaurant_id,
                branch_ids=payload.branch_ids,
                actor=actor,
            )
        elif payload.role in {UserRole.MANAGER, UserRole.WAITER}:
            if actor.role == UserRole.MANAGER and actor.branch_ids:
                validated_branches = list(actor.branch_ids)
            else:
                default_branch_ids = db.scalars(
                    select(Branch.id).where(
                        Branch.restaurant_id == target_restaurant_id,
                        Branch.is_active.is_(True),
                    )
                ).all()
                validated_branches = list(default_branch_ids)

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        restaurant_id=target_restaurant_id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if target_restaurant_id is not None and validated_branches:
        _replace_branch_assignments(
            db,
            user_id=user.id,
            restaurant_id=target_restaurant_id,
            branch_ids=validated_branches,
        )

    record_audit_log(
        db,
        action="users.create",
        resource_type="user",
        resource_id=user.id,
        restaurant_id=target_restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        details={"created_role": user.role.value},
        ip_address=ip_address,
    )
    db.commit()
    return build_user_profile(db, user)


def list_users(
    db: Session,
    *,
    actor: AuthenticatedUser,
    restaurant_id: uuid.UUID | None = None,
    role: UserRole | None = None,
) -> list[UserProfileResponse]:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="You do not have permission to list users.",
            status_code=403,
            code="FORBIDDEN",
        )

    query = select(User).order_by(User.created_at.desc())
    if actor.role == UserRole.SUPER_ADMIN:
        if restaurant_id is not None:
            query = query.where(User.restaurant_id == restaurant_id)
    else:
        query = query.where(User.restaurant_id == actor.restaurant_id)

    if role is not None:
        query = query.where(User.role == role)

    users = db.scalars(query).all()
    return [build_user_profile(db, user) for user in users]


def _get_accessible_user(
    db: Session,
    *,
    user_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise AppError(message="User not found.", status_code=404, code="USER_NOT_FOUND")

    if actor.role == UserRole.SUPER_ADMIN:
        return target

    if target.restaurant_id is None:
        raise AppError(
            message="You do not have permission to access this user.",
            status_code=403,
            code="FORBIDDEN",
        )
    assert_restaurant_access(actor, target.restaurant_id)

    if (
        actor.role == UserRole.MANAGER
        and target.role != UserRole.WAITER
        and target.id != actor.user.id
    ):
        raise AppError(
            message="Managers can only manage waiter accounts.",
            status_code=403,
            code="ROLE_HIERARCHY_VIOLATION",
        )
    return target


def get_user_by_id(
    db: Session,
    *,
    user_id: uuid.UUID,
    actor: AuthenticatedUser,
) -> UserProfileResponse:
    if actor.role == UserRole.WAITER and actor.user.id != user_id:
        raise AppError(
            message="You do not have permission to view other users.",
            status_code=403,
            code="FORBIDDEN",
        )
    target = _get_accessible_user(db, user_id=user_id, actor=actor)
    return build_user_profile(db, target)


def update_user(
    db: Session,
    *,
    user_id: uuid.UUID,
    payload: UpdateUserRequest,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> UserProfileResponse:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="You do not have permission to modify users.",
            status_code=403,
            code="FORBIDDEN",
        )
    target = _get_accessible_user(db, user_id=user_id, actor=actor)

    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.phone is not None:
        target.phone = payload.phone.strip() or None
    if payload.role is not None and payload.role != target.role:
        allowed_targets = ALLOWED_CREATE_ROLES.get(actor.role, frozenset())
        if payload.role not in allowed_targets:
            raise AppError(
                message="You do not have permission to assign this role.",
                status_code=403,
                code="ROLE_HIERARCHY_VIOLATION",
            )
        target.role = payload.role

    if payload.branch_ids is not None and target.restaurant_id is not None:
        validated = _validate_branches_in_restaurant(
            db,
            restaurant_id=target.restaurant_id,
            branch_ids=payload.branch_ids,
            actor=actor,
        )
        _replace_branch_assignments(
            db,
            user_id=target.id,
            restaurant_id=target.restaurant_id,
            branch_ids=validated,
        )

    record_audit_log(
        db,
        action="users.update",
        resource_type="user",
        resource_id=target.id,
        restaurant_id=target.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return build_user_profile(db, target)


def set_user_active_status(
    db: Session,
    *,
    user_id: uuid.UUID,
    is_active: bool,
    actor: AuthenticatedUser,
    ip_address: str | None,
) -> UserProfileResponse:
    if actor.role == UserRole.WAITER:
        raise AppError(
            message="You do not have permission to change account status.",
            status_code=403,
            code="FORBIDDEN",
        )
    if actor.user.id == user_id and not is_active:
        raise AppError(
            message="You cannot suspend your own account.",
            status_code=400,
            code="CANNOT_SELF_SUSPEND",
        )

    target = _get_accessible_user(db, user_id=user_id, actor=actor)
    target.is_active = is_active
    if not is_active:
        revoke_all_user_sessions(db, target.id)

    record_audit_log(
        db,
        action="users.activate" if is_active else "users.suspend",
        resource_type="user",
        resource_id=target.id,
        restaurant_id=target.restaurant_id,
        actor_user_id=actor.user.id,
        actor_role=actor.role.value,
        ip_address=ip_address,
    )
    db.commit()
    return build_user_profile(db, target)
