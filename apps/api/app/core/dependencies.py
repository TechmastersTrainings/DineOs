from dataclasses import dataclass
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, set_tenant_rls_context
from app.core.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TenantContext:
    user_id: uuid.UUID
    role: str
    restaurant_id: uuid.UUID | None
    branch_ids: list[uuid.UUID]
    permissions: set[str]

    @property
    def is_super_admin(self) -> bool:
        return self.role == "SUPER_ADMIN"


async def get_current_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Validate Bearer JWT and bind PostgreSQL RLS tenant context."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
        role = str(payload["role"])
        rid_raw = payload.get("restaurant_id")
        restaurant_id = uuid.UUID(rid_raw) if rid_raw else None
        branch_ids = [uuid.UUID(b) for b in payload.get("branch_ids", [])]
        permissions = set(payload.get("permissions", []))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        ) from exc

    await set_tenant_rls_context(db, restaurant_id)
    return TenantContext(
        user_id=user_id,
        role=role,
        restaurant_id=restaurant_id,
        branch_ids=branch_ids,
        permissions=permissions,
    )


def require_permissions(*required: str):
    """Enforce backend RBAC permissions and active tenant presence."""

    async def _guard(ctx: TenantContext = Depends(get_current_tenant)) -> TenantContext:
        if ctx.restaurant_id is None and not ctx.is_super_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant context required")
        missing = [p for p in required if p not in ctx.permissions]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {', '.join(missing)}",
            )
        return ctx

    return _guard
