"""公告数据访问层"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.announcement import Announcement


class AnnouncementDAO(BaseDAO[Announcement]):
    model = Announcement

    async def list_visible(
        self, db: AsyncSession, department: str, status: int = 1
    ) -> list[Announcement]:
        """查询对指定部门可见的公告"""
        # 转义 LIKE 通配符（% _ \），防止部门名含通配符时扩大匹配范围导致越权读取公告
        safe_dept = department.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = select(Announcement).where(
            Announcement.status == status,
            (Announcement.department_scope == "all")
            | Announcement.department_scope.like(f"%{safe_dept}%", escape="\\"),
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def list_all(self, db: AsyncSession) -> list[Announcement]:
        """查询全部公告（含草稿/下架），供管理角色使用，新→旧"""
        stmt = select(Announcement).order_by(
            Announcement.publish_time.desc(), Announcement.id.desc()
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())


announcement_dao = AnnouncementDAO()
