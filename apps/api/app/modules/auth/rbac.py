from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.foundation import Permission, Role

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "OWNER": [
        "restaurant:read",
        "restaurant:write",
        "branches:read",
        "branches:write",
        "staff:read",
        "staff:write",
        "menu:read",
        "menu:write",
        "tables:read",
        "tables:write",
        "orders:read",
        "orders:write",
        "kds:read",
        "kds:write",
        "billing:read",
        "billing:write",
        "billing:refund",
        "analytics:read",
        "audit:read",
    ],
    "MANAGER": [
        "restaurant:read",
        "branches:read",
        "staff:read",
        "staff:write",
        "menu:read",
        "menu:write",
        "tables:read",
        "tables:write",
        "orders:read",
        "orders:write",
        "kds:read",
        "kds:write",
        "billing:read",
        "billing:write",
        "billing:refund",
        "analytics:read",
    ],
    "WAITER": [
        "tables:read",
        "orders:read",
        "orders:write",
    ],
    "KITCHEN": [
        "kds:read",
        "kds:write",
        "orders:read",
    ],
    "CASHIER": [
        "tables:read",
        "orders:read",
        "billing:read",
        "billing:write",
    ],
}


async def ensure_default_roles(db: AsyncSession) -> dict[str, Role]:
    """Idempotently seed system roles and permissions."""
    existing = (await db.execute(select(Role))).scalars().all()
    role_map = {r.name: r for r in existing}

    for role_name, perms in ROLE_PERMISSIONS.items():
        if role_name not in role_map:
            role = Role(name=role_name, description=f"DineOS {role_name.title()} role")
            db.add(role)
            await db.flush()
            for code in perms:
                db.add(Permission(role_id=role.id, code=code))
            role_map[role_name] = role
    await db.flush()
    return role_map
