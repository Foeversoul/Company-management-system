"""角色与权限关联数据访问层"""
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.permission import Permission
from app.models.role import Role
from app.models.role_permission import RolePermission
from app.models.user import User


class RoleDAO(BaseDAO[Role]):
    model = Role

    async def get_by_code(self, db: AsyncSession, role_code: str) -> Role | None:
        """按角色编码查询"""
        stmt = select(Role).where(Role.role_code == role_code)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, db: AsyncSession, role_name: str) -> Role | None:
        """按角色名称查询（防止创建同名角色）"""
        stmt = select(Role).where(Role.role_name == role_name)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def count_permissions_by_role(self, db: AsyncSession, role_id: int) -> int:
        """统计角色当前已授权权限数量（列表页权限状态展示）"""
        stmt = select(func.count()).select_from(RolePermission).where(RolePermission.role_id == role_id)
        result = await db.execute(stmt)
        return result.scalar() or 0

    async def count_users_by_role(self, db: AsyncSession, role_id: int) -> int:
        """统计角色下用户数量（删除角色前的引用校验）"""
        stmt = select(func.count()).select_from(User).where(User.role_id == role_id)
        result = await db.execute(stmt)
        return result.scalar() or 0

    async def get_permission_codes_by_role(self, db: AsyncSession, role_id: int) -> list[str]:
        """查询角色拥有的权限码列表（权限实时校验用）"""
        stmt = (
            select(Permission.permission_code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_permission_paths_by_role(self, db: AsyncSession, role_id: int) -> list[str]:
        """查询角色授权的接口路径列表（RBAC 中间件路径匹配用）"""
        stmt = (
            select(Permission.route_path)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        result = await db.execute(stmt)
        return [p for p in result.scalars().all() if p]

    async def get_permissions_by_role(self, db: AsyncSession, role_id: int) -> list[Permission]:
        """查询角色拥有的所有权限（RBAC 中间件用）"""
        stmt = (
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def delete_role_permissions(self, db: AsyncSession, role_id: int) -> None:
        """删除角色的全部权限关联（全量替换第一步）"""
        await db.execute(
            delete(RolePermission).where(RolePermission.role_id == role_id)
        )
        await db.flush()

    async def add_role_permissions(
        self, db: AsyncSession, role_id: int, permission_ids: list[int]
    ) -> None:
        """为角色批量新增权限关联（全量替换第二步，permission_ids 需已去重校验）"""
        for permission_id in permission_ids:
            db.add(RolePermission(role_id=role_id, permission_id=permission_id))
        await db.flush()


role_dao = RoleDAO()
