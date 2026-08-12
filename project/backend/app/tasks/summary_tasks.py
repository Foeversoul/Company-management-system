"""对话摘要异步任务

由 Celery worker 在后台执行，避免摘要生成阻塞主请求链路。
worker 进程内使用常驻事件循环，复用 Redis/HTTP 连接，避免跨事件循环复用问题。
"""
import asyncio
from functools import lru_cache

from loguru import logger

from app.core.config import settings
from app.services import cloud_llm_service, memory_service
from app.tasks.celery_app import celery_app


@lru_cache(maxsize=1)
def _event_loop() -> asyncio.AbstractEventLoop:
    """获取 worker 进程内常驻事件循环

    redis_client / httpx 等 asyncio 客户端连接与事件循环绑定，
    常驻单一 loop 可复用连接；每次新建 loop 会导致跨 loop 复用报错。
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    return loop


async def _generate_summary(user_id: int, session_id: str) -> str | None:
    """执行摘要生成核心逻辑（与 summary_service.maybe_summarize 一致）"""
    if not await memory_service.should_summarize(user_id, session_id):
        return None

    history = await memory_service.get_history(
        user_id, session_id, max_rounds=settings.MEMORY_SUMMARY_INTERVAL
    )
    if len(history) < 2:
        return None

    summary = await cloud_llm_service.generate_summary(history, max_words=50)
    await memory_service.save_summary(user_id, session_id, summary)
    logger.info("会话 {}/{} 已生成摘要: {}", user_id, session_id, summary[:30])
    return summary


@celery_app.task(name="chat.generate_summary")
def generate_summary_task(user_id: int, session_id: str) -> dict:
    """异步生成对话摘要（worker 后台执行）

    Args:
        user_id: 会话归属用户（隔离命名空间）
        session_id: 会话 ID

    Returns:
        {"user_id": int, "session_id": str, "summary": str | None}；失败时 summary 为 None
    """
    try:
        summary = _event_loop().run_until_complete(_generate_summary(user_id, session_id))
        return {"user_id": user_id, "session_id": session_id, "summary": summary}
    except Exception as e:
        logger.warning("摘要任务执行失败: user={} session={} err={}", user_id, session_id, e)
        return {"user_id": user_id, "session_id": session_id, "summary": None}
