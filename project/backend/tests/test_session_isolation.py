"""会话隔离与多用户并发测试

覆盖本需求的核心安全目标：
1. Redis 会话上下文（memory_service）以 user_id 为命名空间，杜绝跨用户串扰
2. 多用户并发对话时，各自会话上下文严格独立
3. 会话清理（clear_session）只影响本用户上下文，不波及其他用户
4. 多用户并发查询历史时，强制携带各自 user_id 隔离条件
"""
import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from app.dao.conversation_history_dao import conversation_history_dao
from app.schemas.chat import HistoryQuery
from app.services import history_service, memory_service


class FakeListRedis:
    """内存版 Redis 客户端，支持 List/计数/过期语义（memory_service 专用）"""

    def __init__(self) -> None:
        self._strs: dict[str, str] = {}
        self._lists: dict[str, list[str]] = {}
        self._counters: dict[str, int] = {}

    async def get(self, key: str) -> str | None:
        return self._strs.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self._strs[key] = value
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for k in keys:
            for store in (self._strs, self._lists, self._counters):
                if store.pop(k, None) is not None:
                    removed += 1
        return removed

    @staticmethod
    def _normalize(index: int, length: int) -> int:
        """Redis 负索引语义：-1 表示最后一个元素"""
        return index + length if index < 0 else index

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        lst = self._lists.get(key, [])
        length = len(lst)
        if length == 0:
            return []
        s = max(self._normalize(start, length), 0)
        e = min(self._normalize(end, length), length - 1)
        if s > e:
            return []
        return lst[s:e + 1]

    async def rpush(self, key: str, *values: str) -> int:
        lst = self._lists.setdefault(key, [])
        lst.extend(values)
        return len(lst)

    async def ltrim(self, key: str, start: int, end: int) -> None:
        lst = self._lists.get(key, [])
        length = len(lst)
        s = max(self._normalize(start, length), 0)
        e = min(self._normalize(end, length), length - 1)
        self._lists[key] = lst[s:e + 1] if s <= e else []

    async def incr(self, key: str) -> int:
        self._counters[key] = self._counters.get(key, 0) + 1
        return self._counters[key]

    async def expire(self, key: str, seconds: int) -> bool:
        return True


class TestRedisKeyIsolation:
    """Redis key 必须以 user_id 为命名空间，同名会话互不冲突"""

    def test_session_key_contains_user_id(self):
        assert memory_service._session_key(1, "s1") == "chat:session:1:s1"
        assert memory_service._session_key(2, "s1") != memory_service._session_key(1, "s1")

    def test_summary_and_round_keys_also_isolated(self):
        assert memory_service._summary_key(1, "s1") != memory_service._summary_key(2, "s1")
        assert memory_service._round_count_key(1, "s1") != memory_service._round_count_key(2, "s1")

    @pytest.mark.asyncio
    async def test_clear_session_only_affects_own_namespace(self, monkeypatch):
        """清理本用户会话不应影响其他用户相同 session_id 的上下文"""
        fake = FakeListRedis()
        monkeypatch.setattr(memory_service, "redis_client", fake)

        await memory_service.save_message(1, "s1", "user", "A 的消息")
        await memory_service.save_message(2, "s1", "user", "B 的消息")

        await memory_service.clear_session(1, "s1")

        assert await memory_service.get_history(1, "s1") == []
        history_b = await memory_service.get_history(2, "s1")
        assert len(history_b) == 1
        assert history_b[0]["content"] == "B 的消息"


class TestSessionContextIsolation:
    """不同用户即使使用相同 session_id，会话上下文也互不可见"""

    @pytest.mark.asyncio
    async def test_context_not_shared_between_users(self, monkeypatch):
        fake = FakeListRedis()
        monkeypatch.setattr(memory_service, "redis_client", fake)
        sid = "shared-session-id"

        await memory_service.save_message(1, sid, "user", "A 的工资是多少")
        await memory_service.save_message(1, sid, "assistant", "A 的工资是 10000")
        await memory_service.save_message(2, sid, "user", "B 的年终奖是多少")

        ctx_a = await memory_service.build_context(1, sid)
        ctx_b = await memory_service.build_context(2, sid)

        contents_a = [m["content"] for m in ctx_a]
        contents_b = [m["content"] for m in ctx_b]
        assert any("A 的工资" in c for c in contents_a)
        assert not any("A 的工资" in c for c in contents_b)
        assert any("B 的年终奖" in c for c in contents_b)
        assert not any("B 的年终奖" in c for c in contents_a)


class TestConcurrentSessionIsolation:
    """多用户并发对话时，各自上下文保持独立（核心并发场景）"""

    @staticmethod
    async def _user_speaks(user_id: int, session_id: str, texts: list[str]) -> None:
        """模拟单个用户连续对话若干轮"""
        for text in texts:
            await memory_service.save_message(user_id, session_id, "user", text)
            await memory_service.save_message(user_id, session_id, "assistant", f"回复:{text}")

    @pytest.mark.asyncio
    async def test_concurrent_users_isolated(self, monkeypatch):
        fake = FakeListRedis()
        monkeypatch.setattr(memory_service, "redis_client", fake)
        sid = "concurrent-shared-session"

        # 模拟两个用户"连续登录"后同时使用系统，且共享同一 session_id
        await asyncio.gather(
            self._user_speaks(1, sid, [f"a{i}" for i in range(1, 6)]),
            self._user_speaks(2, sid, [f"b{i}" for i in range(1, 6)]),
        )

        ctx_a = await memory_service.build_context(1, sid)
        ctx_b = await memory_service.build_context(2, sid)

        contents_a = [m["content"] for m in ctx_a]
        contents_b = [m["content"] for m in ctx_b]

        # 用户 1 完整保留自己的 5 轮对话，且不含用户 2 的任何消息
        assert len(contents_a) == 10
        assert all(c.startswith(("a", "回复:a")) for c in contents_a)
        # 用户 2 完整保留自己的 5 轮对话，且不含用户 1 的任何消息
        assert len(contents_b) == 10
        assert all(c.startswith(("b", "回复:b")) for c in contents_b)


class TestConcurrentHistoryQueryIsolation:
    """多用户并发查询历史时，强制携带各自 user_id 隔离条件"""

    @pytest.mark.asyncio
    async def test_concurrent_queries_carry_own_user_id(self, boss_user, employee_user):
        mocked = AsyncMock(return_value=([], 0))
        with patch.object(conversation_history_dao, "list_history", mocked):
            await asyncio.gather(
                history_service.list_history(
                    db=AsyncMock(), user=boss_user, query=HistoryQuery(page=1, page_size=10)
                ),
                history_service.list_history(
                    db=AsyncMock(), user=employee_user, query=HistoryQuery(page=1, page_size=10)
                ),
            )

        # 每次并发查询都必须携带各自 user_id，不可能串访他人记录
        user_ids = {call.kwargs["user_id"] for call in mocked.call_args_list}
        assert user_ids == {boss_user.user_id, employee_user.user_id}
