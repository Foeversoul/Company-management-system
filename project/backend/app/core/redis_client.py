"""Redis 异步客户端

提供连接池与会话存储、缓存、限流等场景的统一访问入口。
"""
from typing import Optional

import redis.asyncio as aioredis

from app.core.config import settings

# 异步 Redis 连接池
redis_client: aioredis.Redis = aioredis.from_url(
    settings.redis_url,
    decode_responses=True,
    max_connections=20,
    health_check_interval=30,
)


async def get_redis() -> aioredis.Redis:
    """获取 Redis 客户端单例"""
    return redis_client


async def close_redis() -> None:
    """关闭 Redis 连接，应用退出时调用"""
    await redis_client.close()


# ===== 常用快捷方法 =====
async def cache_set(key: str, value: str, ttl: int = 3600) -> None:
    """设置缓存"""
    await redis_client.set(key, value, ex=ttl)


async def cache_get(key: str) -> Optional[str]:
    """获取缓存"""
    return await redis_client.get(key)


async def cache_delete(key: str) -> None:
    """删除缓存"""
    await redis_client.delete(key)
