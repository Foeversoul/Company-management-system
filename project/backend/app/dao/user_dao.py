"""用户数据访问层"""
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.user import User


class UserDAO(BaseDAO[User]):
    model = User

    async def get_by_username(self, db: AsyncSession, username: str) -> User | None:
        """按用户名查询（登录校验用）"""
        stmt = select(User).where(User.username == username)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_department(self, db: AsyncSession, department: str) -> list[User]:
        """按部门查询用户"""
        stmt = select(User).where(User.department == department, User.status == 1)
        result = await db.execute(stmt)
        return list(result.scalars().all())


user_dao = UserDAO()
