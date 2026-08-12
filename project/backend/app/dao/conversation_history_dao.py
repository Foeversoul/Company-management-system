"""对话历史数据访问层

核心原则：**所有查询强制按 user_id 过滤**，从 DAO 层保证不同用户的
对话数据完全隔离，前端无法通过传参绕过。
"""
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.conversation_history import ConversationHistory
from app.utils.time_utils import now_cn


class ConversationHistoryDAO(BaseDAO[ConversationHistory]):
    model = ConversationHistory

    async def create_record(
        self,
        db: AsyncSession,
        user_id: int,
        session_id: str,
        role: str,
        content: str,
        model_type: str | None = None,
        consume_time: int | None = None,
        fallback_used: bool = False,
    ) -> ConversationHistory:
        """落库一条对话消息（用户提问或 AI 回答）"""
        return await self.create(db, {
            "user_id": user_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "model_type": model_type,
            "consume_time": consume_time,
            "fallback_used": fallback_used,
            # 统一东八区墙上时间（naive），与模型默认值保持一致
            "created_at": now_cn().replace(tzinfo=None),
        })

    async def list_history(
        self,
        db: AsyncSession,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        session_id: str | None = None,
    ) -> tuple[list[ConversationHistory], int]:
        """分页查询某用户的对话历史

        Args:
            user_id: 用户 ID（隔离维度，强制过滤）
            start_time: 起始时间（含），None 不限
            end_time: 结束时间（含），None 不限
            session_id: 按会话过滤，None 不限

        Returns:
            (当前页记录列表, 总记录数)
        """
        conditions = [ConversationHistory.user_id == user_id]
        if start_time is not None:
            conditions.append(ConversationHistory.created_at >= start_time)
        if end_time is not None:
            conditions.append(ConversationHistory.created_at <= end_time)
        if session_id:
            conditions.append(ConversationHistory.session_id == session_id)

        # 按创建时间倒序（同刻按 id 倒序稳定排序），保证最新对话在前
        stmt = (
            select(ConversationHistory)
            .where(*conditions)
            .order_by(
                ConversationHistory.created_at.desc(),
                ConversationHistory.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        count_stmt = select(func.count()).select_from(ConversationHistory).where(*conditions)

        result = await db.execute(stmt)
        total_result = await db.execute(count_stmt)
        rows = list(result.scalars().all())
        total = total_result.scalar() or 0
        return rows, total


conversation_history_dao = ConversationHistoryDAO()
