"""系统日志数据访问层

提供批量写入、组合筛选分页、聚合统计与过期清理。
查询条件（级别/模块/关键词/用户/请求ID/时间范围）均可选组合，
列表与计数查询复用同一条件构造，保证分页统计准确。
"""
from datetime import datetime

from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.system_log import SystemLog


class SystemLogDAO(BaseDAO[SystemLog]):
    model = SystemLog

    async def bulk_create(self, db: AsyncSession, records: list[dict]) -> None:
        """批量写入日志（writer 一次性批量落库，减少连接往返）"""
        if not records:
            return
        await db.execute(insert(SystemLog), records)

    def _apply_filters(
        self,
        stmt,
        level: str | None,
        module: str | None,
        keyword: str | None,
        user_id: int | None,
        request_id: str | None,
        start_time: datetime | None,
        end_time: datetime | None,
    ):
        """注入通用筛选条件（列表与计数查询复用）"""
        if level:
            stmt = stmt.where(SystemLog.level == level)
        if module:
            stmt = stmt.where(SystemLog.module.like(f"%{module}%"))
        if user_id is not None:
            stmt = stmt.where(SystemLog.user_id == user_id)
        if request_id:
            stmt = stmt.where(SystemLog.request_id == request_id)
        if start_time is not None:
            stmt = stmt.where(SystemLog.created_at >= start_time)
        if end_time is not None:
            stmt = stmt.where(SystemLog.created_at <= end_time)
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(
                or_(
                    SystemLog.message.like(like),
                    SystemLog.detail.like(like),
                    SystemLog.function.like(like),
                )
            )
        return stmt

    async def search(
        self,
        db: AsyncSession,
        *,
        level: str | None = None,
        module: str | None = None,
        keyword: str | None = None,
        user_id: int | None = None,
        request_id: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SystemLog], int]:
        """分页筛选系统日志，返回 (当前页记录, 总数)"""
        base = self._apply_filters(
            select(SystemLog),
            level, module, keyword, user_id, request_id, start_time, end_time,
        )

        # 总数（与 items 同条件）
        count_stmt = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0

        # 分页列表
        items_stmt = (
            base.order_by(SystemLog.created_at.desc(), SystemLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = await db.execute(items_stmt)
        return list(rows.scalars().all()), total

    async def stats(
        self,
        db: AsyncSession,
        *,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        module: str | None = None,
    ) -> dict:
        """日志聚合统计：按级别分布 + 按小时时间线

        用于日志分析（如快速定位错误集中时段、级别构成）。
        """
        base = self._apply_filters(
            select(SystemLog),
            None, module, None, None, None, start_time, end_time,
        )

        # 按级别聚合
        level_stmt = (
            select(SystemLog.level, func.count().label("cnt"))
            .select_from(base.subquery())
            .group_by(SystemLog.level)
        )
        level_rows = (await db.execute(level_stmt)).all()
        by_level = {row[0]: row[1] for row in level_rows}

        # 按小时聚合（时间线）
        hour_expr = func.date_format(SystemLog.created_at, "%Y-%m-%d %H:00")
        hour_stmt = (
            select(hour_expr.label("hour"), func.count().label("cnt"))
            .select_from(base.subquery())
            .group_by(hour_expr)
            .order_by(hour_expr)
        )
        hour_rows = (await db.execute(hour_stmt)).all()
        by_hour = [{"hour": row[0], "count": row[1]} for row in hour_rows]

        return {"by_level": by_level, "by_hour": by_hour}

    async def cleanup(self, db: AsyncSession, before: datetime) -> int:
        """删除早于 before 的过期日志，返回删除条数"""
        result = await db.execute(
            delete(SystemLog).where(SystemLog.created_at < before)
        )
        return result.rowcount or 0


system_log_dao = SystemLogDAO()
