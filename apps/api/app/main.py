from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import Base, engine
import app.models  # noqa: F401
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.inventory.router import router as inventory_router
from app.modules.kitchen.router import router as kitchen_router
from app.modules.menu.router import router as menu_router
from app.modules.orders.router import router as orders_router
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
            ):
                try:
                    await conn.execute(text(stmt))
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

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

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
    app.include_router(inventory_router, prefix=settings.api_prefix)
    app.include_router(promotions_router, prefix=settings.api_prefix)
    app.include_router(realtime_router)

    return app


app = create_app()
