"""权限数据访问层"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.permission import Permission


class PermissionDAO(BaseDAO[Permission]):
    model = Permission

    async def get_by_route_method(
        self, db: AsyncSession, route_path: str, method: str
    ) -> Permission | None:
        """按路由路径与方法查询权限（RBAC 校验用）"""
        stmt = select(Permission).where(
            Permission.route_path == route_path,
            Permission.method == method.upper(),
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()


permission_dao = PermissionDAO()
