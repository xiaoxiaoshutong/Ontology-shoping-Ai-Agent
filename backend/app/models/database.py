"""数据库连接与会话管理。

Mock 模式（默认）下完全不加载 SQLAlchemy 异步驱动，保证脚手架零数据库依赖、开箱可跑；
真实模式由 USE_MOCK_DATA=false 切换，需要 docker compose up -d postgres。
"""
from collections.abc import AsyncGenerator

from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

_engine = None
_session_factory = None


class Base(DeclarativeBase):
    """ORM 基类。"""


def _load_async_modules():
    """真实模式才加载异步驱动（Mock 模式无需 greenlet/asyncpg）。"""
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    return AsyncSession, async_sessionmaker, create_async_engine


def get_engine():
    global _engine
    if _engine is None:
        if settings.use_mock_data:
            raise RuntimeError("Mock 模式下不提供数据库引擎")
        _, _, create_async_engine = _load_async_modules()
        _engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        AsyncSession, async_sessionmaker, _ = _load_async_modules()
        _session_factory = async_sessionmaker(
            bind=get_engine(), class_=AsyncSession, expire_on_commit=False
        )
    return _session_factory


async def get_db() -> AsyncGenerator:
    """FastAPI 依赖注入用的会话。Mock 模式直接返回 None。"""
    if settings.use_mock_data:
        yield None
        return
    async with get_session_factory()() as session:
        yield session


async def init_db() -> None:
    """建表。Mock 模式跳过。"""
    if settings.use_mock_data:
        return
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
