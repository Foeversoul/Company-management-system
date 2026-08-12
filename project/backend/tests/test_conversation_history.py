"""对话历史功能测试

覆盖核心安全与查询逻辑：
1. 用户隔离：list_history 强制按当前用户 user_id 过滤
2. 默认时间窗口：未传时间时默认最近 24 小时
3. 时间筛选：start_time / end_time 精确透传（东八区规范化）
4. 落库：create_record 写入完整字段；save_conversation 独立事务提交
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.dao.conversation_history_dao import conversation_history_dao
from app.schemas.chat import HistoryQuery
from app.services import history_service
from app.utils.time_utils import CN_TZ, now_cn


def _make_fake_session() -> AsyncMock:
    """构造带同步 add 的异步 fake 会话

    BaseDAO.create 会同步调用 db.add(obj)；AsyncMock 的 add 会返回
    未 await 的 coroutine 造成 RuntimeWarning，故覆盖为普通函数。
    """
    session = AsyncMock()
    session.add = lambda obj: None
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


class TestSaveConversation:
    """落库测试：独立事务 + 失败不影响主流程"""

    @pytest.mark.asyncio
    async def test_create_record_includes_all_fields(self):
        """create_record 应写入完整字段（含东八区时间）"""

        class FakeDB:
            """同步 add + 异步 flush/refresh 的最小 DB 替身"""

            def __init__(self):
                self.added = []

            def add(self, obj):
                self.added.append(obj)

            async def flush(self):
                pass

            async def refresh(self, obj):
                pass

        db = FakeDB()
        created = await conversation_history_dao.create_record(
            db, user_id=3, session_id="sess_x", role="assistant",
            content="回答", model_type="rag", consume_time=120, fallback_used=True,
        )

        added = db.added[0]
        assert added.user_id == 3
        assert added.session_id == "sess_x"
        assert added.role == "assistant"
        assert added.content == "回答"
        assert added.model_type == "rag"
        assert added.consume_time == 120
        assert added.fallback_used is True
        # 创建时间显式写入东八区墙上时间（naive）
        assert added.created_at.tzinfo is None
        assert created is not None

    @pytest.mark.asyncio
    async def test_save_conversation_commits_independently(self):
        """save_conversation 使用独立会话并 commit（与主事务隔离）"""
        fake_session = _make_fake_session()

        with patch.object(history_service, "AsyncSessionLocal", return_value=fake_session):
            await history_service.save_conversation(
                db=None, user_id=3, session_id="sess_x", role="user", content="提问"
            )

        # 独立会话提交
        fake_session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_save_conversation_failure_swallowed(self):
        """落库失败应被吞掉（仅记日志），不向上抛异常影响对话主流程"""
        fake_session = _make_fake_session()
        fake_session.commit.side_effect = RuntimeError("db down")

        with patch.object(history_service, "AsyncSessionLocal", return_value=fake_session):
            # 不应抛出任何异常
            await history_service.save_conversation(
                db=None, user_id=3, session_id="sess_x", role="user", content="提问"
            )


class TestListHistory:
    """分页查询测试：隔离、时间窗口、时间筛选"""

    def _mock_dao(self, rows=None, total=0):
        """mock DAO 返回 (rows, total)"""
        return AsyncMock(return_value=(rows or [], total))

    @pytest.mark.asyncio
    async def test_forces_user_isolation(self, employee_user):
        """历史查询强制使用当前用户 user_id，避免越权访问他人记录"""
        mocked = self._mock_dao()
        with patch.object(conversation_history_dao, "list_history", mocked):
            await history_service.list_history(
                db=AsyncMock(),
                user=employee_user,
                query=HistoryQuery(page=1, page_size=20),
            )

        # 必须以 employee_user.user_id(=3) 作为隔离条件
        assert mocked.await_args.kwargs["user_id"] == employee_user.user_id

    @pytest.mark.asyncio
    async def test_default_window_is_24h(self, employee_user):
        """未指定时间范围时，默认查询最近 24 小时"""
        mocked = self._mock_dao()
        before = now_cn() - timedelta(hours=24)
        with patch.object(conversation_history_dao, "list_history", mocked):
            await history_service.list_history(
                db=AsyncMock(),
                user=employee_user,
                query=HistoryQuery(page=1, page_size=20),
            )

        kwargs = mocked.await_args.kwargs
        assert kwargs["start_time"] is not None
        assert kwargs["end_time"] is None
        # 窗口下界约等于 24 小时前（允许少量执行时差）
        assert before - timedelta(seconds=30) <= kwargs["start_time"] <= now_cn()

    @pytest.mark.asyncio
    async def test_time_filter_passed_through(self, employee_user):
        """显式指定时间范围时应精确透传给 DAO（统一为东八区 naive 时间）"""
        start = now_cn() - timedelta(hours=2)
        end = now_cn() - timedelta(hours=1)
        # service 内部会去除时区偏移，比较时使用转换后的值
        expected_start = start.astimezone(CN_TZ).replace(tzinfo=None)
        expected_end = end.astimezone(CN_TZ).replace(tzinfo=None)

        mocked = self._mock_dao()
        with patch.object(conversation_history_dao, "list_history", mocked):
            await history_service.list_history(
                db=AsyncMock(),
                user=employee_user,
                query=HistoryQuery(
                    page=2, page_size=10, start_time=start, end_time=end
                ),
            )

        kwargs = mocked.await_args.kwargs
        assert kwargs["page"] == 2
        assert kwargs["page_size"] == 10
        assert kwargs["start_time"] == expected_start
        assert kwargs["end_time"] == expected_end

    @pytest.mark.asyncio
    async def test_timezone_normalized_to_cn(self, employee_user):
        """携带时区偏移的时间应转换为东八区无时区时间（与库内存储一致）"""
        # UTC 的 now 转换为东八区墙上时间
        utc_now = datetime.now(timezone.utc)
        expected = utc_now.astimezone(CN_TZ).replace(tzinfo=None)

        mocked = self._mock_dao()
        with patch.object(conversation_history_dao, "list_history", mocked):
            await history_service.list_history(
                db=AsyncMock(),
                user=employee_user,
                query=HistoryQuery(page=1, page_size=20, start_time=utc_now),
            )

        assert mocked.await_args.kwargs["start_time"] == expected

    @pytest.mark.asyncio
    async def test_result_shape(self, employee_user):
        """返回结构包含 total/page/page_size/items，且时间序列化为 ISO 字符串"""
        row = SimpleNamespace(
            id=1, session_id="sess_x", role="user", content="提问",
            model_type=None, consume_time=None, fallback_used=False,
            created_at=now_cn(),
        )
        mocked = self._mock_dao(rows=[row], total=1)
        with patch.object(conversation_history_dao, "list_history", mocked):
            result = await history_service.list_history(
                db=AsyncMock(),
                user=employee_user,
                query=HistoryQuery(page=1, page_size=20),
            )

        assert result.total == 1
        assert result.page == 1
        assert result.page_size == 20
        assert len(result.items) == 1
        item = result.items[0]
        assert item["role"] == "user"
        assert item["content"] == "提问"
        assert item["created_at"].endswith("+00:00") is False  # ISO 字符串


class TestQueryValidation:
    """查询参数校验"""

    def test_start_after_end_rejected(self):
        """起始时间晚于结束时间应校验失败"""
        with pytest.raises(ValueError):
            HistoryQuery(
                page=1, page_size=20,
                start_time=now_cn(),
                end_time=now_cn() - timedelta(hours=1),
            )

    def test_valid_range_accepted(self):
        """合法时间范围可通过校验"""
        q = HistoryQuery(
            page=1, page_size=20,
            start_time=now_cn() - timedelta(hours=2),
            end_time=now_cn(),
        )
        assert q.start_time is not None
