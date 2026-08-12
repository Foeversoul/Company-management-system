"""数据库初始化脚本

执行建表 SQL 与种子数据初始化。
用法：python scripts/init_db.py
"""
import asyncio

from loguru import logger

from app.core.database import engine
from app.models.base import Base
# 导入所有模型以触发表创建
from app.models import (  # noqa: F401
    announcement, chat_record, operation_log, permission,
    role, role_permission, salary, user,
)


async def init_database() -> None:
    """创建所有表（开发环境用，生产环境用 Alembic 迁移）"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("数据库表创建完成")


async def main() -> None:
    logger.info("开始初始化数据库...")
    await init_database()
    logger.info("数据库初始化完成")


if __name__ == "__main__":
    asyncio.run(main())
