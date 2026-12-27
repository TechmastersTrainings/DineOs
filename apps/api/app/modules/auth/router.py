import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.permissions import AuthenticatedUser, get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.models.auth import LoginHistory, UserSession
from app.models.enums import UserRole
from app.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginHistoryResponse,
    LoginRequest,
    MessageResponse,
    OnboardRestaurantRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenResponse,
    UserProfileResponse,
)
from app.modules.auth.service import (
    authenticate_user,
    build_user_profile,
    create_password_reset,
    logout_session,
    onboard_restaurant_account,
    reset_password_with_token,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path=f"{settings.api_v1_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
    )


@router.post("/login", response_model=TokenResponse, summary="Sign in to DineOS")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    enforce_rate_limit(request, scope="auth_login")
    access_token, expires_at, raw_refresh, profile = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_refresh_cookie(response, raw_refresh)
    return TokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        user=profile,
    )


@router.post(
    "/onboard-restaurant",
    response_model=TokenResponse,
    status_code=201,
    summary="Self-service restaurant onboarding",
)
def onboard_restaurant(
    payload: OnboardRestaurantRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    enforce_rate_limit(request, scope="auth_onboard", limit=10)
    access_token, expires_at, raw_refresh, profile = onboard_restaurant_account(
        db,
        payload=payload,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_refresh_cookie(response, raw_refresh)
    return TokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        user=profile,
    )


@router.post("/refresh", response_model=TokenResponse, summary="Rotate refresh token")
def refresh_token(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
    db: Session = Depends(get_db),
) -> TokenResponse:
    enforce_rate_limit(request, scope="auth_refresh", limit=40)
    raw_token = cookie_token or (payload.refresh_token if payload else None)
    if not raw_token:
        raise AppError(
            message="Refresh token is missing.",
            status_code=401,
            code="MISSING_REFRESH_TOKEN",
        )
    access_token, expires_at, new_raw_refresh, profile = rotate_refresh_token(
        db,
        raw_refresh_token=raw_token,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    _set_refresh_cookie(response, new_raw_refresh)
    return TokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        user=profile,
    )


@router.post("/logout", response_model=MessageResponse, summary="Sign out and revoke session")
def logout(
    request: Request,
    response: Response,
    cookie_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
    db: Session = Depends(get_db),
) -> MessageResponse:
    logout_session(db, raw_refresh_token=cookie_token, ip_address=_client_ip(request))
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out successfully.")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request a password reset link",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    enforce_rate_limit(request, scope="auth_forgot_password", limit=10)
    create_password_reset(db, email=payload.email, ip_address=_client_ip(request))
    # Always return a generic response to prevent account email enumeration.
    return MessageResponse(
        message=(
            "If an active account matches that email, password reset instructions "
            "have been prepared."
        )
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password with a valid token",
)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    enforce_rate_limit(request, scope="auth_reset_password", limit=10)
    reset_password_with_token(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
    )
    return MessageResponse(
        message="Your password has been updated and all previous sessions were signed out."
    )


@router.get("/me", response_model=UserProfileResponse, summary="Get current user profile")
def get_me(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return build_user_profile(db, current.user)


@router.get(
    "/sessions",
    response_model=list[SessionResponse],
    summary="List active sessions for the current user",
)
def list_my_sessions(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionResponse]:
    now = datetime.now(UTC)
    rows = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == current.user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        .order_by(desc(UserSession.created_at))
    ).all()
    return [
        SessionResponse(
            id=row.id,
            ip_address=row.ip_address,
            user_agent=row.user_agent,
            created_at=row.created_at,
            expires_at=row.expires_at,
            is_current=row.id == current.session_id,
        )
        for row in rows
    ]


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
    summary="Revoke one of the current user's sessions",
)
def revoke_my_session(
    session_id: uuid.UUID,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    session = db.get(UserSession, session_id)
    if session is None or session.user_id != current.user.id:
        raise AppError(
            message="Session not found.",
            status_code=404,
            code="SESSION_NOT_FOUND",
        )
    logout_session(
        db, raw_refresh_token=None, session_id=session.id, ip_address=_client_ip(request)
    )
    return MessageResponse(message="Session revoked successfully.")


@router.get(
    "/login-history",
    response_model=list[LoginHistoryResponse],
    summary="View scoped login history",
)
def list_login_history(
    limit: int = 50,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LoginHistoryResponse]:
    capped_limit = max(1, min(limit, 100))
    query = select(LoginHistory).order_by(desc(LoginHistory.created_at)).limit(capped_limit)

    if current.role == UserRole.SUPER_ADMIN:
        pass
    elif current.role == UserRole.OWNER:
        query = query.where(LoginHistory.restaurant_id == current.restaurant_id)
    else:
        query = query.where(LoginHistory.user_id == current.user.id)

    rows = db.scalars(query).all()
    return [
        LoginHistoryResponse(
            id=row.id,
            user_id=row.user_id,
            email_attempted=row.email_attempted,
            success=row.success,
            failure_reason=row.failure_reason,
            ip_address=row.ip_address,
            user_agent=row.user_agent,
            created_at=row.created_at,
        )
        for row in rows
    ]
