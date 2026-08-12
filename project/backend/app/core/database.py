"""数据库连接模块

基于 SQLAlchemy 2.0 异步引擎，提供 AsyncSession 工厂与 FastAPI 依赖注入。
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

# 异步引擎：连接池大小、超时、回收策略适配后端服务
engine = create_async_engine(
    settings.database_url,
    echo=settings.BACKEND_DEBUG,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=3600,
    pool_pre_ping=True,
)

# 异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：提供数据库会话，请求结束自动提交与关闭

    写操作（flush）在请求正常结束后自动 commit；异常时 rollback。
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            # 请求处理成功结束后提交事务，确保持久化写操作
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
