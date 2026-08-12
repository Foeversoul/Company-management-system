"""对话历史业务服务

职责：
1. 落库对话历史（独立会话 + 事务，失败仅记日志，不阻塞对话主流程）
2. 分页查询当前用户历史（强制 user_id 隔离，默认最近 24 小时，支持时间筛选）
"""
from datetime import datetime, timedelta

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.dao.conversation_history_dao import conversation_history_dao
from app.schemas.common import PageResult
from app.services.data_scope import CurrentUser
from app.utils.time_utils import CN_TZ, now_cn

# 默认时间窗口：未指定时间范围时查询最近 24 小时
DEFAULT_WINDOW_HOURS = 24


def _to_cn_naive(dt: datetime | None) -> datetime | None:
    """将时间统一为东八区墙上时间（去偏移）

    库中 created_at 存的是东八区无时区时间（naive）；查询参数若携带时区偏移，
    需先转换到东八区再去偏移，否则与库内值比较会出现偏差。
    """
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(CN_TZ).replace(tzinfo=None)
    return dt


async def save_conversation(
    db: AsyncSession,
    user_id: int,
    session_id: str,
    role: str,
    content: str,
    model_type: str | None = None,
    consume_time: int | None = None,
    fallback_used: bool = False,
) -> None:
    """落库一条对话消息（独立会话，失败不影响对话主流程）

    使用独立 AsyncSessionLocal 与主请求事务隔离：即使历史落库失败，
    对话响应、Redis 记忆、审计日志等主流程不受影响。
    """
    try:
        async with AsyncSessionLocal() as session:
            await conversation_history_dao.create_record(
                session,
                user_id=user_id,
                session_id=session_id,
                role=role,
                content=content,
                model_type=model_type,
                consume_time=consume_time,
                fallback_used=fallback_used,
            )
            await session.commit()
    except Exception as e:
        logger.warning("对话历史落库失败: user={} role={} err={}", user_id, role, e)


async def list_history(
    db: AsyncSession,
    user: CurrentUser,
    query,
) -> PageResult:
    """分页查询当前用户对话历史

    - 强制按 user.user_id 过滤，保证用户间数据完全隔离
    - 未指定时间范围时，默认查询最近 24 小时
    - 支持 start_time / end_time 精确时间段筛选

    Args:
        query: HistoryQuery 实例（page / page_size / start_time / end_time / session_id）
    """
    start_time = _to_cn_naive(query.start_time)
    end_time = _to_cn_naive(query.end_time)

    # 需求默认视图：最近 24 小时内的全部对话
    if start_time is None and end_time is None:
        start_time = now_cn() - timedelta(hours=DEFAULT_WINDOW_HOURS)

    rows, total = await conversation_history_dao.list_history(
        db,
        user_id=user.user_id,
        page=query.page,
        page_size=query.page_size,
        start_time=start_time,
        end_time=end_time,
        session_id=query.session_id,
    )

    items = [
        {
            "id": r.id,
            "session_id": r.session_id,
            "role": r.role,
            "content": r.content,
            "model_type": r.model_type,
            "consume_time": r.consume_time,
            "fallback_used": r.fallback_used,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return PageResult(total=total, page=query.page, page_size=query.page_size, items=items)
