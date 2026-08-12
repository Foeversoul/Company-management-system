"""用户级限流服务

基于 Redis 滑动窗口实现，普通员工每分钟最多 10 次请求。
"""
from loguru import logger

from app.core.config import settings
from app.core.exceptions import BizException, ErrorCode
from app.core.redis_client import redis_client

# Lua 脚本：原子执行 incr + 首次 expire，避免 expire 单独失败导致 key 永不过期（用户被永久限流）
_RATE_LIMIT_LUA = """
local c = redis.call('incr', KEYS[1])
if c == 1 then
    redis.call('expire', KEYS[1], ARGV[1])
end
return c
"""


async def check_rate_limit(
    user_id: int, scope: str = "write", limit: int | None = None
) -> None:
    """检查用户是否超过请求频率限制

    使用 Redis 计数器 + TTL 实现固定窗口限流；按 scope（chat/read/write）
    使用独立计数键，使不同接口类型互不挤占。

    Args:
        user_id: 用户 ID
        scope: 限流分组（chat=AI 对话 / read=读接口 / write=写操作），
               不同分组使用独立计数器与上限
        limit: 每分钟最大请求数，默认取配置

    Raises:
        BizException: 超过限流时抛出 RATE_LIMITED
    """
    max_requests = limit or settings.RATE_LIMIT_PER_MINUTE
    key = f"rate_limit:{user_id}:{scope}"

    # 用 Lua 脚本保证 incr + 首次 expire 原子性，避免 expire 单独失败导致 key 永不过期（用户被永久限流）
    current = await redis_client.eval(_RATE_LIMIT_LUA, 1, key, settings.RATE_LIMIT_WINDOW)

    if current > max_requests:
        logger.warning("用户 {} 请求频率超限: {}/分钟 (scope={})", user_id, current, scope)
        raise BizException(
            ErrorCode.RATE_LIMITED,
            f"请求过于频繁，每分钟最多 {max_requests} 次，请稍后再试",
        )
