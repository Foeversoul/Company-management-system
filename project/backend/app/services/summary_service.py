"""对话摘要服务

每完成 3 轮对话，调用云端大模型生成 50 字以内摘要，
替换原始历史存入 System Message，既保留上下文语义又控制 Token 长度。
"""
from loguru import logger

from app.services import memory_service, cloud_llm_service
from app.core.config import settings


async def maybe_summarize(user_id: int, session_id: str) -> str | None:
    """判断并执行摘要生成

    Args:
        user_id: 会话归属用户（隔离命名空间，防止跨用户摘要串扰）
        session_id: 会话 ID

    Returns:
        生成的摘要文本，未生成返回 None
    """
    should = await memory_service.should_summarize(user_id, session_id)
    if not should:
        return None

    history = await memory_service.get_history(
        user_id, session_id, max_rounds=settings.MEMORY_SUMMARY_INTERVAL
    )
    if len(history) < 2:
        return None

    try:
        summary = await cloud_llm_service.generate_summary(history, max_words=50)
        await memory_service.save_summary(user_id, session_id, summary)
        logger.info("会话 {}/{} 已生成摘要: {}", user_id, session_id, summary[:30])
        return summary
    except Exception as e:
        logger.warning("摘要生成失败，跳过: {}", e)
        return None
