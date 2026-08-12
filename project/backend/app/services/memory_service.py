"""对话记忆服务

基于 Redis List 存储会话上下文：
- 滑动窗口保留最近 5 轮对话
- TTL 24 小时自动过期
- 每 3 轮生成摘要压缩上下文

并发安全说明：使用 Redis List 的 RPUSH 原子追加消息，避免原先
read-modify-write（GET → append → SET）在并发请求下丢失对话历史。
"""
import json
from typing import Any

from loguru import logger

from app.core.config import settings
from app.core.redis_client import redis_client

# 会话消息最大保留条数（足够覆盖摘要窗口 + 滑动窗口，超出后 LTRIM 裁剪）
_MAX_MESSAGES = 100


def _session_key(user_id: int, session_id: str) -> str:
    """构造 Redis 会话存储 key

    以 user_id 为命名空间前缀：不同用户即使使用相同 session_id 也互不可见，
    从存储层杜绝跨用户会话上下文串扰。
    """
    return f"chat:session:{user_id}:{session_id}"


def _summary_key(user_id: int, session_id: str) -> str:
    """构造会话摘要 key（含 user_id 命名空间）"""
    return f"chat:summary:{user_id}:{session_id}"


def _round_count_key(user_id: int, session_id: str) -> str:
    """构造对话轮数计数 key（含 user_id 命名空间）"""
    return f"chat:rounds:{user_id}:{session_id}"


async def get_history(
    user_id: int, session_id: str, max_rounds: int | None = None
) -> list[dict[str, str]]:
    """获取会话历史上下文

    Args:
        user_id: 会话归属用户（隔离命名空间，防止跨用户串扰）
        session_id: 会话 ID
        max_rounds: 最大返回轮数，默认取配置

    Returns:
        历史消息列表 [{"role": "user", "content": "..."}, ...]
    """
    rounds = max_rounds or settings.MEMORY_WINDOW_ROUNDS
    # LRANGE 取最近 rounds*2 条（每轮 = user + assistant 两条）
    raw_list = await redis_client.lrange(_session_key(user_id, session_id), -rounds * 2, -1)
    if not raw_list:
        return []
    return [json.loads(raw) for raw in raw_list]


async def save_message(user_id: int, session_id: str, role: str, content: str) -> None:
    """保存单条消息到会话上下文

    使用 RPUSH 原子追加，避免并发请求间 read-modify-write 覆盖丢失历史。
    """
    key = _session_key(user_id, session_id)
    msg = json.dumps({"role": role, "content": content}, ensure_ascii=False)
    # RPUSH 原子追加，并发安全
    await redis_client.rpush(key, msg)
    await redis_client.expire(key, settings.MEMORY_SESSION_TTL)
    # 仅保留最近 _MAX_MESSAGES 条，防止无限增长
    await redis_client.ltrim(key, -_MAX_MESSAGES, -1)


async def get_summary(user_id: int, session_id: str) -> str | None:
    """获取会话摘要（若有）"""
    return await redis_client.get(_summary_key(user_id, session_id))


async def save_summary(user_id: int, session_id: str, summary: str) -> None:
    """保存会话摘要"""
    await redis_client.set(
        _summary_key(user_id, session_id),
        summary,
        ex=settings.MEMORY_SESSION_TTL,
    )


async def increment_round(user_id: int, session_id: str) -> int:
    """递增对话轮数，返回当前轮数"""
    key = _round_count_key(user_id, session_id)
    count = await redis_client.incr(key)
    await redis_client.expire(key, settings.MEMORY_SESSION_TTL)
    return count


async def should_summarize(user_id: int, session_id: str) -> bool:
    """判断是否需要生成摘要（每 N 轮一次）"""
    count = await increment_round(user_id, session_id)
    return count % settings.MEMORY_SUMMARY_INTERVAL == 0


async def build_context(user_id: int, session_id: str) -> list[dict[str, str]]:
    """构建发给模型的完整上下文

    策略：摘要作为 system 消息 + 最近 5 轮历史
    """
    summary = await get_summary(user_id, session_id)
    history = await get_history(user_id, session_id)
    if summary:
        # 摘要作为首条 system 消息
        return [{"role": "system", "content": f"[对话摘要] {summary}"}] + history
    return history


async def clear_session(user_id: int, session_id: str) -> None:
    """清空会话上下文（登出/切换用户时调用，避免残留数据串扰）"""
    await redis_client.delete(
        _session_key(user_id, session_id),
        _summary_key(user_id, session_id),
        _round_count_key(user_id, session_id),
    )
