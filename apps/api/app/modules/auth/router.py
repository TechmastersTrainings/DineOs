from datetime import UTC, datetime, timedelta
import re
import uuid

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import TenantContext, get_current_tenant
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.foundation import Branch, Permission, RefreshToken, Restaurant, Role, Staff, User
from app.modules.audit.service import record_audit_log
from app.modules.auth.rbac import ensure_default_roles
from app.modules.auth.schemas import LoginRequest, OnboardingRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Auth & Onboarding"])
REFRESH_COOKIE = "dineos_refresh_token"


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "restaurant"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


async def _issue_tokens(
    db: AsyncSession,
    response: Response,
    *,
    user: User,
    role_name: str,
    restaurant_id: uuid.UUID | None,
    branch_ids: list[uuid.UUID],
    permissions: list[str],
    family_id: uuid.UUID | None = None,
) -> TokenResponse:
    settings = get_settings()
    raw_refresh = generate_refresh_token()
    fam = family_id or uuid.uuid4()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=fam,
            token_hash=hash_token(raw_refresh),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    access_token = create_access_token(
        user_id=user.id,
        role=role_name,
        restaurant_id=restaurant_id,
        branch_ids=branch_ids,
        permissions=permissions,
    )
    _set_refresh_cookie(response, raw_refresh)
    return TokenResponse(
        access_token=access_token,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=role_name,
        restaurant_id=restaurant_id,
        branch_ids=branch_ids,
        permissions=permissions,
    )


async def _load_user_membership(db: AsyncSession, user: User):
    if user.is_super_admin:
        return "SUPER_ADMIN", None, [], ["platform:admin"]

    stmt = (
        select(Staff, Role)
        .join(Role, Staff.role_id == Role.id)
        .where(Staff.user_id == user.id, Staff.is_active.is_(True), Staff.deleted_at.is_(None))
    )
    row = (await db.execute(stmt)).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No active restaurant membership")
    staff, role = row
    perms = (
        await db.execute(select(Permission.code).where(Permission.role_id == role.id))
    ).scalars().all()
    branch_ids = [uuid.UUID(b) for b in staff.branch_ids]
    return role.name, staff.restaurant_id, branch_ids, list(perms)


@router.post("/onboard", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def onboard_restaurant(
    payload: OnboardingRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    existing = (await db.execute(select(User).where(User.email == payload.owner_email.lower()))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    role_map = await ensure_default_roles(db)
    restaurant = Restaurant(
        name=payload.restaurant_name.strip(),
        slug=_slugify(payload.restaurant_name),
        status="TRIAL",
        gstin=payload.gstin,
        phone=payload.owner_phone,
        email=payload.owner_email.lower(),
    )
    db.add(restaurant)
    await db.flush()

    branch = Branch(
        restaurant_id=restaurant.id,
        name=payload.branch_name.strip(),
        code="MAIN",
        city=payload.branch_city,
        phone=payload.owner_phone,
    )
    db.add(branch)
    await db.flush()

    user = User(
        email=payload.owner_email.lower(),
        full_name=payload.owner_name.strip(),
        phone=payload.owner_phone,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()

    owner_role = role_map["OWNER"]
    db.add(
        Staff(
            restaurant_id=restaurant.id,
            user_id=user.id,
            role_id=owner_role.id,
            branch_ids=[str(branch.id)],
        )
    )
    await record_audit_log(
        db,
        restaurant_id=restaurant.id,
        actor_user_id=user.id,
        action="RESTAURANT_ONBOARDED",
        resource_type="restaurant",
        resource_id=str(restaurant.id),
        metadata={"branch_id": str(branch.id)},
    )
    perms = (
        await db.execute(select(Permission.code).where(Permission.role_id == owner_role.id))
    ).scalars().all()
    token_resp = await _issue_tokens(
        db,
        response,
        user=user,
        role_name="OWNER",
        restaurant_id=restaurant.id,
        branch_ids=[branch.id],
        permissions=list(perms),
    )
    await db.commit()
    return token_resp


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    user = (
        await db.execute(
            select(User).where(User.email == payload.email.lower(), User.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    role_name, restaurant_id, branch_ids, perms = await _load_user_membership(db, user)
    if payload.portal:
        allowed_by_portal = {
            "ADMIN": {"OWNER", "MANAGER", "SUPER_ADMIN"},
            "WAITER": {"WAITER"},
            "KITCHEN": {"KITCHEN"},
            "CASHIER": {"CASHIER"},
        }
        if role_name not in allowed_by_portal[payload.portal]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"{role_name} accounts cannot sign in to the {payload.portal} login portal.",
            )
    await record_audit_log(
        db,
        restaurant_id=restaurant_id,
        actor_user_id=user.id,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
    )
    token_resp = await _issue_tokens(
        db,
        response,
        user=user,
        role_name=role_name,
        restaurant_id=restaurant_id,
        branch_ids=branch_ids,
        permissions=perms,
    )
    await db.commit()
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    response: Response,
    db: AsyncSession = Depends(get_db),
    raw_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
):
    if not raw_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing")

    token_row = (
        await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    ).scalar_one_or_none()

    if not token_row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    now = datetime.now(UTC)
    if token_row.revoked_at is not None:
        # Reuse detected: revoke entire token family
        family_tokens = (
            await db.execute(select(RefreshToken).where(RefreshToken.family_id == token_row.family_id))
        ).scalars().all()
        for t in family_tokens:
            t.revoked_at = now
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token reuse detected")

    exp = token_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    token_row.revoked_at = now
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive")

    role_name, restaurant_id, branch_ids, perms = await _load_user_membership(db, user)
    token_resp = await _issue_tokens(
        db,
        response,
        user=user,
        role_name=role_name,
        restaurant_id=restaurant_id,
        branch_ids=branch_ids,
        permissions=perms,
        family_id=token_row.family_id,
    )
    await db.commit()
    return token_resp


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db),
    raw_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
):
    if raw_refresh:
        token_row = (
            await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
        ).scalar_one_or_none()
        if token_row and token_row.revoked_at is None:
            token_row.revoked_at = datetime.now(UTC)
            await db.commit()
    response.delete_cookie(key=REFRESH_COOKIE, path="/api/v1/auth")


@router.get("/me")
async def get_me(ctx: TenantContext = Depends(get_current_tenant), db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == ctx.user_id))).scalar_one()
    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": ctx.role,
        "restaurant_id": ctx.restaurant_id,
        "branch_ids": ctx.branch_ids,
        "permissions": sorted(ctx.permissions),
    }
