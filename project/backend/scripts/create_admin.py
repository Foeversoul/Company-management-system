"""创建管理员账号脚本

用法：python scripts/create_admin.py
"""
import asyncio

from loguru import logger

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.role import Role
from app.models.user import User


async def create_admin() -> None:
    async with AsyncSessionLocal() as db:
        # 查询 boss 角色
        from sqlalchemy import select
        stmt = select(Role).where(Role.role_code == "boss")
        result = await db.execute(stmt)
        role = result.scalar_one_or_none()
        if role is None:
            logger.error("未找到 boss 角色，请先执行 seed_data.py")
            return

        admin = User(
            username="admin",
            password_hash=hash_password("admin123456"),
            role_id=role.id,
            real_name="系统管理员",
            department="管理层",
            status=1,
        )
        db.add(admin)
        await db.commit()
        logger.info("管理员账号创建成功: admin / admin123456")


if __name__ == "__main__":
    asyncio.run(create_admin())
