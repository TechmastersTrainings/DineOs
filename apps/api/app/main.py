from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.database import Base, async_session_factory, engine
from app.core.security import hash_password
import app.models  # noqa: F401
from app.models.foundation import User
from app.modules.governance.service import backfill_existing_codes, report_system_incident
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.inventory.router import router as inventory_router
from app.modules.kitchen.router import router as kitchen_router
from app.modules.menu.router import router as menu_router
from app.modules.orders.router import router as orders_router
from app.modules.platform.db_router import router as db_portal_router
from app.modules.platform.router import router as platform_router
from app.modules.promotions.router import router as promotions_router
from app.modules.realtime.hub import router as realtime_router
from app.modules.restaurants.router import router as restaurants_router
from app.modules.service.router import router as service_router
from app.modules.staff.router import router as staff_router
from app.modules.tables.router import router as tables_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.app_env == "development" and settings.database_url.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            # Non-destructive column upgrades for existing local SQLite dev DB
            for stmt in (
                "ALTER TABLE table_sessions ADD COLUMN expires_at DATETIME",
                "ALTER TABLE orders ADD COLUMN round_number INTEGER NOT NULL DEFAULT 1",
                "ALTER TABLE orders ADD COLUMN waiter_id CHAR(32)",
                "ALTER TABLE orders ADD COLUMN customer_summary VARCHAR(255)",
                "ALTER TABLE restaurants ADD COLUMN restaurant_code VARCHAR(32)",
                "ALTER TABLE staff ADD COLUMN staff_code VARCHAR(32)",
                "ALTER TABLE staff ADD COLUMN created_by_user_id CHAR(32)",
                "ALTER TABLE staff ADD COLUMN last_login_at DATETIME",
                "ALTER TABLE staff ADD COLUMN last_active_at DATETIME",
                "ALTER TABLE table_session_guests ADD COLUMN whatsapp_number VARCHAR(32)",
                "ALTER TABLE dining_tables ADD COLUMN assigned_waiter_id CHAR(32)",
                "ALTER TABLE dining_tables ADD COLUMN previous_waiter_name VARCHAR(160)",
                "ALTER TABLE service_requests ADD COLUMN assigned_waiter_id CHAR(32)",
            ):
                try:
                    await conn.execute(text(stmt))
                except Exception:
                    pass
        async with async_session_factory() as db:
            await backfill_existing_codes(db)

    if settings.super_admin_email and settings.super_admin_password:
        try:
            async with async_session_factory() as db:
                email = settings.super_admin_email.strip().lower()
                existing_sa = await db.scalar(select(User).where(User.email == email))
                if not existing_sa:
                    db.add(
                        User(
                            email=email,
                            full_name="Techmasters Super Admin",
                            password_hash=hash_password(settings.super_admin_password),
                            is_super_admin=True,
                            is_active=True,
                        )
                    )
                    await db.commit()
                elif not existing_sa.is_super_admin:
                    existing_sa.is_super_admin = True
                    existing_sa.is_active = True
                    await db.commit()
        except Exception:
            pass
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DineOS API",
        description="DineOS — The Operating System for Restaurants (Techmasters Innovations Pvt Ltd)",
        version="0.3.0",
        lifespan=lifespan,
    )

    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        try:
            async with async_session_factory() as db:
                await report_system_incident(
                    db,
                    restaurant_id=None,
                    affected_module=request.url.path.split("/")[3] if len(request.url.path.split("/")) > 3 else "api",
                    error_category="UNHANDLED_EXCEPTION",
                    description=f"Unhandled API error on {request.method} {request.url.path}",
                    severity="CRITICAL",
                    request_path=request.url.path,
                    status_code=500,
                    detail=type(exc).__name__,
                )
                await db.commit()
        except Exception:
            pass
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @app.get("/health/live", tags=["Health"])
    async def health_live():
        return {"status": "ok", "service": "dineos-api"}

    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(restaurants_router, prefix=settings.api_prefix)
    app.include_router(staff_router, prefix=settings.api_prefix)
    app.include_router(tables_router, prefix=settings.api_prefix)
    app.include_router(menu_router, prefix=settings.api_prefix)
    app.include_router(orders_router, prefix=settings.api_prefix)
    app.include_router(kitchen_router, prefix=settings.api_prefix)
    app.include_router(service_router, prefix=settings.api_prefix)
    app.include_router(billing_router, prefix=settings.api_prefix)
    app.include_router(analytics_router, prefix=settings.api_prefix)
    app.include_router(platform_router, prefix=settings.api_prefix)
    app.include_router(db_portal_router, prefix=settings.api_prefix)
    app.include_router(inventory_router, prefix=settings.api_prefix)
    app.include_router(promotions_router, prefix=settings.api_prefix)
    app.include_router(realtime_router)

    return app


app = create_app()
