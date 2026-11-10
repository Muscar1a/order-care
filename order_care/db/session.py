"""Quản lý kết nối AsyncSession cho SQLAlchemy — M1-01."""

import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

if sys.platform == "win32":
    import asyncio

    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from order_care.db.config import db_settings

connect_args = {}
if "psycopg" in db_settings.database_url:
    # Disable prepared statements for compatibility with PgBouncer / Supabase transaction pooler (port 6543)
    connect_args["prepare_threshold"] = None

async_engine: AsyncEngine = create_async_engine(
    db_settings.database_url,
    echo=db_settings.db_echo,
    pool_size=db_settings.db_pool_size,
    max_overflow=db_settings.db_max_overflow,
    connect_args=connect_args,
)

async_session_factory = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency cung cấp AsyncSession cho FastAPI."""
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def transaction_scope() -> AsyncGenerator[AsyncSession, None]:
    """Context manager chạy giao dịch nghiệp vụ có tự động rollback nếu lỗi."""
    async with async_session_factory() as session, session.begin():
        yield session
