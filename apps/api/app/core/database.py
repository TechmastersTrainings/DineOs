from collections.abc import AsyncGenerator
import uuid
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base SQLAlchemy 2.x declarative model."""


settings = get_settings()

_engine_kwargs: dict = {"echo": False, "future": True}
if not settings.sqlalchemy_database_url.startswith("sqlite"):
    _engine_kwargs["pool_size"] = settings.database_pool_size
    _engine_kwargs["max_overflow"] = settings.database_max_overflow

engine = create_async_engine(settings.sqlalchemy_database_url, **_engine_kwargs)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session."""
    async with async_session_factory() as session:
        yield session


async def set_tenant_rls_context(session: AsyncSession, restaurant_id: uuid.UUID | None) -> None:
    """Bind PostgreSQL Row-Level Security tenant context for the current transaction."""
    if session.bind and session.bind.dialect.name == "postgresql":
        val = str(restaurant_id) if restaurant_id else ""
        await session.execute(
            text("SELECT set_config('app.current_restaurant_id', :rid, true)"),
            {"rid": val},
        )
