"""系统日志模块测试（完整日志系统需求）

覆盖：
1. 敏感信息脱敏：password/secret/Bearer Token/JWT 均被掩码；默认 extra（request_id/user_id）注入
2. AsyncLogWriter 记录解析：级别名、extra、东八区时间、异常堆栈转 detail
3. 查询服务：筛选条件透传 DAO、PageResult 结构、时间 ISO 序列化
4. DAO 筛选条件构造：各条件注入 SQL、列表与计数同条件
5. DAO 聚合统计：按级别 + 按小时分布
6. 访问控制：仅 boss 可查询（require_role 拒绝其他角色）
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.logging import _sanitize_record
from app.dao.system_log_dao import SystemLogDAO
from app.schemas.common import PageResult
from app.services import log_service
from app.services.log_service import AsyncLogWriter


# ===== 隐私脱敏（_sanitize_record 同时承担默认 extra 注入） =====
class TestSanitizeRecord:
    def _record(self, message: str) -> dict:
        """构造最小 Loguru record"""
        return {"message": message, "extra": {}}

    def test_default_extra_injected(self):
        """request_id / user_id 缺省时注入 '-' 占位，保证格式稳定"""
        record = self._record("hello")
        assert _sanitize_record(record) is True
        assert record["extra"]["request_id"] == "-"
        assert record["extra"]["user_id"] == "-"

    def test_existing_extra_preserved(self):
        record = {"message": "hi", "extra": {"request_id": "abc", "user_id": 1}}
        _sanitize_record(record)
        assert record["extra"]["request_id"] == "abc"
        assert record["extra"]["user_id"] == 1

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("password=supersecret123", "password=***"),
            ("secret: abc123def", "secret: ***"),
            ("api_key=sk-1234567890abcdef", "api_key=***"),
            ("Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.xyz", "Authorization: Bearer ***"),
            ("token: abcdef123456", "token: ***"),
        ],
    )
    def test_sensitive_values_masked(self, raw, expected):
        """密码/密钥/Bearer Token 均脱敏，不落入日志"""
        record = self._record(raw)
        _sanitize_record(record)
        assert record["message"] == expected

    def test_normal_message_untouched(self):
        msg = "用户登录成功，IP=127.0.0.1"
        record = self._record(msg)
        _sanitize_record(record)
        assert record["message"] == msg


# ===== AsyncLogWriter：record 解析 =====
class TestRecordParsing:
    def _record(self, **overrides) -> dict:
        data = {
            "level": SimpleNamespace(name="ERROR", no=40),
            "name": "app.services.chat_service",
            "function": "chat_stream",
            "line": 88,
            "time": datetime(2026, 8, 11, 10, 30, 0),
            "message": "调用云端模型失败",
            "extra": {"request_id": "abc123", "user_id": 3},
            "exception": None,
        }
        data.update(overrides)
        return data

    def test_basic_fields(self):
        row = AsyncLogWriter._to_row(self._record())
        assert row["level"] == "ERROR"
        assert row["module"] == "app.services.chat_service"
        assert row["function"] == "chat_stream"
        assert row["line"] == 88
        assert row["request_id"] == "abc123"
        assert row["user_id"] == 3
        assert row["message"] == "调用云端模型失败"
        assert row["detail"] is None
        # 时间按东八区存储（naive 墙上时间）
        assert row["created_at"] == datetime(2026, 8, 11, 10, 30, 0)

    def test_exception_formatted_as_stacktrace(self):
        try:
            raise ValueError("boom")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
        row = AsyncLogWriter._to_row(self._record(exception=exc_info))
        assert row["detail"]
        assert "ValueError: boom" in row["detail"]

    def test_extra_missing_defaults_to_none(self):
        row = AsyncLogWriter._to_row(self._record(extra={}))
        assert row["request_id"] is None
        assert row["user_id"] is None


# ===== 查询服务 =====
class TestListSystemLogs:
    @pytest.mark.asyncio
    async def test_paginated_result_with_serialization(self):
        """筛选条件透传 DAO，返回 PageResult，时间为 ISO 格式"""
        rows = [
            SimpleNamespace(
                id=1, level="ERROR", module="app.services.chat_service",
                function="chat_stream", line=88,
                request_id="abc", user_id=3, message="调用云端模型失败",
                detail="Traceback ...", created_at=datetime(2026, 8, 11, 10, 30, 0),
            )
        ]
        with patch(
            "app.services.log_service.system_log_dao.search",
            new=AsyncMock(return_value=(rows, 1)),
        ) as mock_search:
            result = await log_service.list_system_logs(
                None, level="ERROR", module="chat", keyword="失败",
                user_id=3, request_id="abc",
                start_time=datetime(2026, 8, 1), end_time=datetime(2026, 8, 11),
                page=1, page_size=20,
            )
        assert isinstance(result, PageResult)
        assert result.total == 1
        item = result.items[0]
        assert item["level"] == "ERROR"
        assert item["user_id"] == 3
        assert item["created_at"] == "2026-08-11T10:30:00"
        # 筛选条件原样透传
        call_kwargs = mock_search.await_args.kwargs
        assert call_kwargs["level"] == "ERROR"
        assert call_kwargs["module"] == "chat"
        assert call_kwargs["keyword"] == "失败"
        assert call_kwargs["request_id"] == "abc"
        assert call_kwargs["page"] == 1


class TestGetLogStats:
    @pytest.mark.asyncio
    async def test_stats_passthrough(self):
        """统计参数透传 DAO，原样返回聚合结果"""
        expected = {
            "by_level": {"ERROR": 5, "WARNING": 3},
            "by_hour": [{"hour": "2026-08-11 10:00", "count": 4}],
        }
        with patch(
            "app.services.log_service.system_log_dao.stats",
            new=AsyncMock(return_value=expected),
        ) as mock_stats:
            result = await log_service.get_log_stats(
                None, start_time=datetime(2026, 8, 1), module="salary"
            )
        assert result == expected
        assert mock_stats.await_args.kwargs["module"] == "salary"


# ===== DAO 筛选条件构造（不依赖真实 DB，直接检查编译后 SQL） =====
class TestDaoFilters:
    def _apply(self, **filters):
        from sqlalchemy import select

        from app.models.system_log import SystemLog

        stmt = select(SystemLog)
        return SystemLogDAO()._apply_filters(
            stmt,
            filters.get("level"),
            filters.get("module"),
            filters.get("keyword"),
            filters.get("user_id"),
            filters.get("request_id"),
            filters.get("start_time"),
            filters.get("end_time"),
        ).compile(compile_kwargs={"literal_binds": True})

    def test_combined_filters_in_sql(self):
        """组合筛选条件全部注入 SQL"""
        sql = str(self._apply(
            level="ERROR", module="chat", keyword="失败",
            user_id=3, request_id="abc",
            start_time=datetime(2026, 8, 1), end_time=datetime(2026, 8, 11),
        ))
        assert "system_logs.level = 'ERROR'" in sql
        assert "system_logs.module LIKE '%chat%'" in sql
        assert "system_logs.user_id = 3" in sql
        assert "system_logs.request_id = 'abc'" in sql
        assert "system_logs.created_at >= '2026-08-01" in sql
        assert "system_logs.created_at <= '2026-08-11" in sql
        assert "system_logs.message LIKE '%失败%'" in sql

    def test_no_filters_no_where_condition(self):
        sql = str(self._apply())
        assert "WHERE" not in sql


class TestDaoSearch:
    @pytest.mark.asyncio
    async def test_search_splits_count_and_items(self):
        """search 先取同条件总数，再取分页列表"""
        rows = [
            SimpleNamespace(id=1, level="ERROR", created_at=datetime(2026, 8, 11)),
            SimpleNamespace(id=2, level="ERROR", created_at=datetime(2026, 8, 11)),
        ]

        class FakeDB:
            async def execute(self, stmt):
                if "count(" in str(stmt).lower():
                    class _Scalar:
                        def scalar(self):
                            return 2
                    return _Scalar()
                return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: rows))

        items, total = await SystemLogDAO().search(
            FakeDB(), level="ERROR", user_id=3, page=1, page_size=20
        )
        assert total == 2
        assert len(items) == 2


class TestDaoStats:
    @pytest.mark.asyncio
    async def test_stats_group_by_level_and_hour(self):
        """按级别与按小时聚合结果组装"""

        class FakeDB:
            async def execute(self, stmt):
                sql = str(stmt)
                if "date_format" in sql.lower():
                    return SimpleNamespace(all=lambda: [
                        ("2026-08-11 10:00", 4), ("2026-08-11 11:00", 1),
                    ])
                return SimpleNamespace(all=lambda: [
                    ("ERROR", 5), ("WARNING", 3),
                ])

        result = await SystemLogDAO().stats(FakeDB(), module="salary")
        assert result["by_level"] == {"ERROR": 5, "WARNING": 3}
        assert result["by_hour"] == [
            {"hour": "2026-08-11 10:00", "count": 4},
            {"hour": "2026-08-11 11:00", "count": 1},
        ]


# ===== 访问控制：仅 boss 可查询分析 =====
class TestAccessControl:
    @pytest.mark.asyncio
    async def test_boss_allowed(self, boss_user):
        from app.api.deps import require_role

        check = require_role("boss")
        assert await check(boss_user) is boss_user

    @pytest.mark.asyncio
    async def test_employee_forbidden(self, employee_user):
        from app.api.deps import require_role
        from app.core.exceptions import ForbiddenError

        check = require_role("boss")
        with pytest.raises(ForbiddenError):
            await check(employee_user)
