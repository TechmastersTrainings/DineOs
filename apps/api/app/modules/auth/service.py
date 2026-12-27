import logging
import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.permissions import get_permissions_for_role
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.models.auth import (
    LoginHistory,
    PasswordResetToken,
    User,
    UserBranchAssignment,
    UserSession,
)
from app.models.enums import UserRole
from app.models.tenant import Branch, Restaurant
from app.modules.auth.schemas import OnboardRestaurantRequest, UserProfileResponse

logger = logging.getLogger("dineos.auth")


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def build_user_profile(db: Session, user: User) -> UserProfileResponse:
    branch_ids = list(
        db.scalars(
            select(UserBranchAssignment.branch_id).where(UserBranchAssignment.user_id == user.id)
        ).all()
    )
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        restaurant_id=user.restaurant_id,
        branch_ids=branch_ids,
        permissions=get_permissions_for_role(user.role),
        is_active=user.is_active,
        last_login_at=_as_utc(user.last_login_at),
    )


def _record_login_attempt(
    db: Session,
    *,
    email: str,
    success: bool,
    user: User | None = None,
    failure_reason: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    db.add(
        LoginHistory(
            user_id=user.id if user else None,
            restaurant_id=user.restaurant_id if user else None,
            email_attempted=email.lower().strip(),
            success=success,
            failure_reason=failure_reason,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:255] or None,
        )
    )


def revoke_all_user_sessions(db: Session, user_id: uuid.UUID) -> None:
    now = datetime.now(UTC)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def _slugify_restaurant(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    return slug or f"restaurant-{uuid.uuid4().hex[:8]}"


def onboard_restaurant_account(
    db: Session,
    *,
    payload: OnboardRestaurantRequest,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[str, datetime, str, UserProfileResponse]:
    """Atomically create a restaurant, default branch, owner account, and initial session."""
    normalized_email = payload.owner_email.lower().strip()
    existing = db.scalar(select(User.id).where(User.email == normalized_email))
    if existing is not None:
        raise AppError(
            message="An account with this email already exists.",
            status_code=409,
            code="EMAIL_ALREADY_EXISTS",
        )

    base_slug = _slugify_restaurant(payload.restaurant_name)
    slug = base_slug
    counter = 1
    while db.scalar(select(Restaurant.id).where(Restaurant.slug == slug)) is not None:
        counter += 1
        slug = f"{base_slug}-{counter}"

    now = datetime.now(UTC)
    restaurant = Restaurant(
        name=payload.restaurant_name.strip(),
        slug=slug,
        cuisine_type=payload.cuisine_type.strip() if payload.cuisine_type else None,
        city=payload.city.strip() if payload.city else None,
        contact_email=normalized_email,
        contact_phone=payload.owner_phone.strip() if payload.owner_phone else None,
    )
    db.add(restaurant)
    db.flush()

    branch = Branch(
        restaurant_id=restaurant.id,
        name=payload.branch_name.strip(),
        code="MAIN",
        city=payload.city.strip() if payload.city else None,
        email=normalized_email,
        phone=payload.owner_phone.strip() if payload.owner_phone else None,
    )
    db.add(branch)
    db.flush()

    owner = User(
        email=normalized_email,
        full_name=payload.owner_full_name.strip(),
        phone=payload.owner_phone.strip() if payload.owner_phone else None,
        password_hash=hash_password(payload.owner_password),
        role=UserRole.OWNER,
        restaurant_id=restaurant.id,
        is_active=True,
        last_login_at=now,
    )
    db.add(owner)
    db.flush()

    db.add(
        UserBranchAssignment(
            user_id=owner.id,
            branch_id=branch.id,
            restaurant_id=restaurant.id,
        )
    )

    raw_refresh = generate_opaque_token()
    session = UserSession(
        user_id=owner.id,
        token_family_id=uuid.uuid4(),
        refresh_token_hash=hash_opaque_token(raw_refresh),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] or None,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    db.flush()

    _record_login_attempt(
        db,
        email=normalized_email,
        user=owner,
        success=True,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    record_audit_log(
        db,
        action="restaurants.self_onboard",
        resource_type="restaurant",
        resource_id=restaurant.id,
        restaurant_id=restaurant.id,
        actor_user_id=owner.id,
        actor_role=UserRole.OWNER.value,
        details={"slug": restaurant.slug, "branch_code": branch.code},
        ip_address=ip_address,
    )

    profile = build_user_profile(db, owner)
    access_token, access_expires_at = create_access_token(
        user_id=owner.id,
        role=owner.role.value,
        restaurant_id=restaurant.id,
        branch_ids=profile.branch_ids,
        session_id=session.id,
    )
    db.commit()
    return access_token, access_expires_at, raw_refresh, profile


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[str, datetime, str, UserProfileResponse]:
    normalized_email = email.lower().strip()
    now = datetime.now(UTC)

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        _record_login_attempt(
            db,
            email=normalized_email,
            success=False,
            failure_reason="invalid_credentials",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise AppError(
            message="Invalid email or password.",
            status_code=401,
            code="INVALID_CREDENTIALS",
        )

    locked_until = _as_utc(user.locked_until)
    if locked_until and locked_until > now:
        _record_login_attempt(
            db,
            email=normalized_email,
            user=user,
            success=False,
            failure_reason="account_locked",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise AppError(
            message="Account is temporarily locked due to repeated failed sign-in attempts.",
            status_code=423,
            code="ACCOUNT_LOCKED",
        )

    if not user.is_active:
        _record_login_attempt(
            db,
            email=normalized_email,
            user=user,
            success=False,
            failure_reason="account_suspended",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise AppError(
            message="Your account has been suspended. Contact your administrator.",
            status_code=403,
            code="ACCOUNT_SUSPENDED",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        reason = "invalid_credentials"
        if user.failed_login_attempts >= settings.max_failed_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
            reason = "account_locked_threshold"
        _record_login_attempt(
            db,
            email=normalized_email,
            user=user,
            success=False,
            failure_reason=reason,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise AppError(
            message="Invalid email or password.",
            status_code=401,
            code="INVALID_CREDENTIALS",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    raw_refresh = generate_opaque_token()
    session = UserSession(
        user_id=user.id,
        token_family_id=uuid.uuid4(),
        refresh_token_hash=hash_opaque_token(raw_refresh),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] or None,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    db.flush()

    _record_login_attempt(
        db,
        email=normalized_email,
        user=user,
        success=True,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user_session",
        resource_id=session.id,
        restaurant_id=user.restaurant_id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
    )

    profile = build_user_profile(db, user)
    access_token, access_expires_at = create_access_token(
        user_id=user.id,
        role=user.role.value,
        restaurant_id=user.restaurant_id,
        branch_ids=profile.branch_ids,
        session_id=session.id,
    )
    db.commit()
    return access_token, access_expires_at, raw_refresh, profile


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[str, datetime, str, UserProfileResponse]:
    now = datetime.now(UTC)
    token_hash = hash_opaque_token(raw_refresh_token)
    session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash))

    if session is None:
        raise AppError(
            message="Invalid refresh token.",
            status_code=401,
            code="INVALID_REFRESH_TOKEN",
        )

    # Reuse detection: if an already-revoked token is replayed, revoke the entire family.
    if session.revoked_at is not None:
        db.execute(
            update(UserSession)
            .where(
                UserSession.token_family_id == session.token_family_id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        record_audit_log(
            db,
            action="auth.refresh_token_reuse_detected",
            resource_type="user_session",
            resource_id=session.id,
            actor_user_id=session.user_id,
            ip_address=ip_address,
        )
        db.commit()
        raise AppError(
            message="Session security violation detected. Please sign in again.",
            status_code=401,
            code="TOKEN_REUSE_DETECTED",
        )

    expires_at = _as_utc(session.expires_at)
    if expires_at is None or expires_at <= now:
        session.revoked_at = now
        db.commit()
        raise AppError(
            message="Refresh token has expired. Please sign in again.",
            status_code=401,
            code="REFRESH_TOKEN_EXPIRED",
        )

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise AppError(
            message="Account is inactive.",
            status_code=401,
            code="ACCOUNT_INACTIVE",
        )

    new_raw_refresh = generate_opaque_token()
    new_session = UserSession(
        user_id=user.id,
        token_family_id=session.token_family_id,
        refresh_token_hash=hash_opaque_token(new_raw_refresh),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] or None,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(new_session)
    db.flush()

    session.revoked_at = now
    session.replaced_by_session_id = new_session.id

    profile = build_user_profile(db, user)
    access_token, access_expires_at = create_access_token(
        user_id=user.id,
        role=user.role.value,
        restaurant_id=user.restaurant_id,
        branch_ids=profile.branch_ids,
        session_id=new_session.id,
    )
    db.commit()
    return access_token, access_expires_at, new_raw_refresh, profile


def logout_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    session_id: uuid.UUID | None = None,
    ip_address: str | None = None,
) -> None:
    now = datetime.now(UTC)
    session: UserSession | None = None
    if raw_refresh_token:
        token_hash = hash_opaque_token(raw_refresh_token)
        session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash))
    elif session_id:
        session = db.get(UserSession, session_id)

    if session and session.revoked_at is None:
        session.revoked_at = now
        record_audit_log(
            db,
            action="auth.logout",
            resource_type="user_session",
            resource_id=session.id,
            actor_user_id=session.user_id,
            ip_address=ip_address,
        )
        db.commit()


def create_password_reset(
    db: Session,
    *,
    email: str,
    ip_address: str | None,
) -> str | None:
    """Create a single-use reset token if the active user exists. Returns raw token for delivery."""
    normalized_email = email.lower().strip()
    user = db.scalar(select(User).where(User.email == normalized_email, User.is_active.is_(True)))
    if user is None:
        return None

    raw_token = generate_opaque_token()
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_opaque_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(minutes=settings.password_reset_expire_minutes),
    )
    db.add(reset)
    record_audit_log(
        db,
        action="auth.password_reset_requested",
        resource_type="user",
        resource_id=user.id,
        restaurant_id=user.restaurant_id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
    )
    db.commit()
    if settings.app_env == "development":
        logger.info(
            "Password reset token generated for %s (email delivery pending Phase 17)",
            normalized_email,
        )
    return raw_token


def reset_password_with_token(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    ip_address: str | None,
) -> None:
    now = datetime.now(UTC)
    token_hash = hash_opaque_token(raw_token)
    reset = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))

    if reset is None or reset.used_at is not None:
        raise AppError(
            message="Password reset link is invalid or has already been used.",
            status_code=400,
            code="INVALID_RESET_TOKEN",
        )

    expires_at = _as_utc(reset.expires_at)
    if expires_at is None or expires_at <= now:
        raise AppError(
            message="Password reset link has expired. Please request a new one.",
            status_code=400,
            code="RESET_TOKEN_EXPIRED",
        )

    user = db.get(User, reset.user_id)
    if user is None or not user.is_active:
        raise AppError(
            message="Account is inactive or unavailable.",
            status_code=400,
            code="ACCOUNT_INACTIVE",
        )

    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    reset.used_at = now
    revoke_all_user_sessions(db, user.id)

    record_audit_log(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=user.id,
        restaurant_id=user.restaurant_id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
    )
    db.commit()
