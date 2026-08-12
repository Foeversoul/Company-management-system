"""操作审计日志数据访问层"""
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.operation_log import OperationLog
from app.utils.time_utils import now_cn


class OperationLogDAO(BaseDAO[OperationLog]):
    model = OperationLog

    async def create_log(
        self,
        db: AsyncSession,
        user_id: int,
        operation_type: str,
        target_table: str,
        target_id: int | None = None,
        before_data: dict[str, Any] | None = None,
        after_data: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_name: str | None = None,
        module: str | None = None,
        result: str = "success",
        error_message: str | None = None,
        detail: str | None = None,
    ) -> OperationLog:
        """写入审计日志（所有数据变更操作调用）

        Args:
            user_id: 操作人 ID
            operation_type: create/update/delete/select/check
            target_table: 操作目标表/模块资源
            target_id: 目标记录 ID（可选）
            before_data / after_data: 操作前后快照（JSON）
            user_name: 操作人姓名（冗余存储）
            module: 操作模块
            result: success / failed
            error_message: 失败原因（result=failed 时）
            detail: 操作内容摘要
        """
        return await self.create(db, {
            "user_id": user_id,
            "user_name": user_name,
            "operation_type": operation_type,
            "target_table": target_table,
            "target_id": target_id,
            "module": module,
            "result": result,
            "error_message": error_message,
            "detail": detail,
            "before_data": before_data,
            "after_data": after_data,
            "ip_address": ip_address,
            # 统一使用东八区时间，与 TimestampMixin / time_utils 保持一致
            "operate_time": now_cn(),
        })

    def _apply_filters(
        self,
        stmt,
        user_id: int | None,
        operation_type: str | None,
        module: str | None,
        result: str | None,
        target_table: str | None,
        start_time: datetime | None,
        end_time: datetime | None,
        keyword: str | None,
    ):
        """注入通用筛选条件（列表与计数查询复用，保证 total 与 items 同条件）"""
        if user_id is not None:
            stmt = stmt.where(OperationLog.user_id == user_id)
        if operation_type:
            stmt = stmt.where(OperationLog.operation_type == operation_type)
        if module:
            stmt = stmt.where(OperationLog.module == module)
        if result:
            stmt = stmt.where(OperationLog.result == result)
        if target_table:
            stmt = stmt.where(OperationLog.target_table == target_table)
        if start_time is not None:
            stmt = stmt.where(OperationLog.operate_time >= start_time)
        if end_time is not None:
            stmt = stmt.where(OperationLog.operate_time <= end_time)
        # 关键词：模糊匹配操作内容摘要/失败原因/目标表
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(
                or_(
                    OperationLog.detail.like(like),
                    OperationLog.error_message.like(like),
                    OperationLog.target_table.like(like),
                )
            )
        return stmt

    async def search(
        self,
        db: AsyncSession,
        *,
        user_id: int | None = None,
        operation_type: str | None = None,
        module: str | None = None,
        result: str | None = None,
        target_table: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[OperationLog], int]:
        """分页筛选审计日志，返回 (当前页记录, 总数)

        - 条件全可选，任一组合均支持
        - 列表与总数查询复用 _apply_filters，保证分页统计准确
        """
        base = select(OperationLog).where()
        base = self._apply_filters(
            base, user_id, operation_type, module, result,
            target_table, start_time, end_time, keyword,
        )

        # 总数（与 items 同条件）
        count_stmt = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0

        # 分页列表
        items_stmt = (
            base.order_by(OperationLog.operate_time.desc(), OperationLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = await db.execute(items_stmt)
        return list(rows.scalars().all()), total

    async def list_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100
    ) -> list[OperationLog]:
        """查询全部操作日志（仅 boss 调用）"""
        stmt = (
            select(OperationLog)
            .order_by(OperationLog.operate_time.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def list_permission_checks(
        self, db: AsyncSession, user_id: int | None = None,
        result_filter: str | None = None, limit: int = 100
    ) -> list[OperationLog]:
        """查询权限检查事件日志

        Args:
            user_id: 按操作人过滤
            result_filter: 'success'/'denied'（兼容旧 JSON 快照）或 'failed'，None 表示全部
        """
        stmt = select(OperationLog).where(
            OperationLog.operation_type.in_(["check", "permission_check"])
        )
        if user_id is not None:
            stmt = stmt.where(OperationLog.user_id == user_id)
        if result_filter is not None:
            # 兼容：新 result 字段（success/failed）与旧 after_data.result（success/denied）
            denied = result_filter in ("denied", "failed")
            stmt = stmt.where(
                or_(
                    OperationLog.result == ("failed" if denied else "success"),
                    OperationLog.after_data["result"].as_string() == result_filter,
                )
            )
        stmt = stmt.order_by(OperationLog.operate_time.desc()).limit(limit)
        rows = await db.execute(stmt)
        return list(rows.scalars().all())


operation_log_dao = OperationLogDAO()
