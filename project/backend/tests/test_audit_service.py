"""审计日志模块测试（审计日志完善需求）

覆盖：
1. 数据范围控制：boss 可查全部，其他角色强制仅查自身操作
2. 分页筛选查询：筛选条件原样透传 DAO、PageResult 结构、时间 ISO 序列化
3. 导出：复用同一套筛选条件、limit 作为单次取回上限
4. record_operation：新增维度（user_name/module/result/error_message/detail）透传
5. 权限检查日志：boss 全量、其他角色仅自身
6. DAO 筛选条件构造：各条件注入、总数与列表同条件
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.dao.operation_log_dao import OperationLogDAO
from app.schemas.common import PageResult
from app.services import audit_service


def _log_entity(id: int = 1, **overrides) -> SimpleNamespace:
    """构造审计日志 ORM 实体替身"""
    data = {
        "id": id,
        "user_id": 1,
        "user_name": "李总",
        "module": "salary",
        "operation_type": "create",
        "target_table": "salaries",
        "target_id": 5,
        "detail": "新增工资记录：2026-08 员工#3",
        "result": "success",
        "error_message": None,
        "before_data": None,
        "after_data": {"salary_month": "2026-08"},
        "ip_address": "127.0.0.1",
        "operate_time": datetime(2026, 8, 11, 10, 30, 0),
    }
    data.update(overrides)
    return SimpleNamespace(**data)


class TestApplyScope:
    def test_boss_full_access(self, boss_user):
        """boss 不强制按用户过滤"""
        filters = audit_service._apply_scope(boss_user, {"user_id": None, "module": "salary"})
        assert filters["user_id"] is None
        assert filters["module"] == "salary"

    @pytest.mark.parametrize("role_code", ["finance", "employee"])
    def test_non_boss_forced_own(self, role_code, make_user):
        """其他角色强制仅查自身操作"""
        user = make_user(role_code, user_id=7)
        filters = audit_service._apply_scope(user, {"user_id": 3})
        assert filters["user_id"] == 7  # 用户传入的 user_id 被覆盖


class TestSerializeLog:
    def test_iso_time_and_null_preserved(self):
        """时间 ISO 化、空维度字段原样保留"""
        log = _log_entity(user_name=None, error_message=None)
        data = audit_service._serialize_log(log)
        assert data["operate_time"] == "2026-08-11T10:30:00"
        assert data["user_name"] is None
        assert data["result"] == "success"


class TestListAuditLogs:
    @pytest.mark.asyncio
    async def test_boss_returns_paginated_result(self, boss_user):
        """boss 查询：筛选条件透传 DAO，返回 PageResult"""
        rows = [_log_entity(1), _log_entity(2, user_id=3)]
        with patch(
            "app.services.audit_service.operation_log_dao.search",
            new=AsyncMock(return_value=(rows, 2)),
        ) as mock_search:
            result = await audit_service.list_audit_logs(
                None, boss_user,
                operation_type="create", module="salary", result="success",
                start_time=datetime(2026, 8, 1), end_time=datetime(2026, 8, 11),
                keyword="工资", page=2, page_size=10,
            )
        assert isinstance(result, PageResult)
        assert result.total == 2
        assert result.page == 2
        assert result.page_size == 10
        assert len(result.items) == 2
        # 列表与计数同条件：DAO 调用参数校验
        call_kwargs = mock_search.await_args.kwargs
        assert call_kwargs["operation_type"] == "create"
        assert call_kwargs["module"] == "salary"
        assert call_kwargs["result"] == "success"
        assert call_kwargs["keyword"] == "工资"
        assert call_kwargs["page"] == 2
        assert call_kwargs["page_size"] == 10

    @pytest.mark.asyncio
    async def test_employee_forced_to_own_logs(self, employee_user):
        """employee 查询：即使传其他 user_id 也强制查自身"""
        with patch(
            "app.services.audit_service.operation_log_dao.search",
            new=AsyncMock(return_value=([], 0)),
        ) as mock_search:
            await audit_service.list_audit_logs(None, employee_user, user_id=99)
        assert mock_search.await_args.kwargs["user_id"] == employee_user.user_id


class TestExportAuditLogs:
    @pytest.mark.asyncio
    async def test_limit_as_batch_cap_and_serialize(self, boss_user):
        """导出复用同一套筛选条件，limit 作为单页取回上限"""
        rows = [_log_entity(1)]
        with patch(
            "app.services.audit_service.operation_log_dao.search",
            new=AsyncMock(return_value=(rows, 1)),
        ) as mock_search:
            items = await audit_service.export_audit_logs(
                None, boss_user, module="user", limit=1000,
            )
        assert len(items) == 1
        assert items[0]["module"] == "salary"
        assert mock_search.await_args.kwargs["page"] == 1
        assert mock_search.await_args.kwargs["page_size"] == 1000


class TestRecordOperation:
    @pytest.mark.asyncio
    async def test_new_dimensions_forwarded(self):
        """新增维度参数透传 DAO（user_name/module/result/error_message/detail）"""
        with patch(
            "app.services.audit_service.operation_log_dao.create_log",
            new=AsyncMock(),
        ) as mock_create:
            await audit_service.record_operation(
                None, 1, "update", "users", 2,
                {"status": 0}, {"status": 1},
                ip_address="10.0.0.1",
                user_name="李总", module="user", result="failed",
                error_message="无权限", detail="禁用用户 #2",
            )
        kwargs = mock_create.await_args.args
        assert kwargs[8] == "李总"   # user_name
        assert kwargs[9] == "user"   # module
        assert kwargs[10] == "failed"
        assert kwargs[11] == "无权限"
        assert kwargs[12] == "禁用用户 #2"


class TestPermissionCheckLogs:
    @pytest.mark.asyncio
    async def test_boss_can_query_others(self, boss_user):
        with patch(
            "app.services.audit_service.operation_log_dao.list_permission_checks",
            new=AsyncMock(return_value=[_log_entity(operation_type="check", result="failed")]),
        ) as mock_list:
            items = await audit_service.list_permission_check_logs(None, boss_user, user_id=5, result="failed", limit=50)
        assert mock_list.await_args.args[1] == 5
        assert items[0]["result"] == "failed"
        assert items[0]["user_name"] == "李总"

    @pytest.mark.asyncio
    async def test_employee_forced_own(self, employee_user):
        with patch(
            "app.services.audit_service.operation_log_dao.list_permission_checks",
            new=AsyncMock(return_value=[]),
        ) as mock_list:
            await audit_service.list_permission_check_logs(None, employee_user, user_id=88, limit=10)
        assert mock_list.await_args.args[1] == employee_user.user_id


# ===== DAO 筛选条件构造（不依赖真实 DB，直接检查编译后 SQL） =====
class TestDaoFilters:
    def _apply(self, **filters):
        from sqlalchemy import select
        from app.models.operation_log import OperationLog
        stmt = select(OperationLog)
        return OperationLogDAO()._apply_filters(
            stmt,
            filters.get("user_id"),
            filters.get("operation_type"),
            filters.get("module"),
            filters.get("result"),
            filters.get("target_table"),
            filters.get("start_time"),
            filters.get("end_time"),
            filters.get("keyword"),
        ).compile(compile_kwargs={"literal_binds": True})

    def test_combined_filters_in_sql(self):
        """组合筛选条件全部注入 SQL"""
        sql = str(self._apply(
            user_id=3, operation_type="delete", module="salary",
            result="failed", target_table="salaries",
            start_time=datetime(2026, 8, 1), end_time=datetime(2026, 8, 11),
            keyword="删除",
        ))
        assert "operation_logs.user_id = 3" in sql
        assert "operation_logs.operation_type = 'delete'" in sql
        assert "operation_logs.module = 'salary'" in sql
        assert "operation_logs.result = 'failed'" in sql
        assert "operation_logs.target_table = 'salaries'" in sql
        assert "operation_logs.operate_time >= '2026-08-01" in sql
        assert "operation_logs.operate_time <= '2026-08-11" in sql
        assert "operation_logs.detail LIKE '%删除%'" in sql

    def test_no_filters_no_where_condition(self):
        """无条件时 SQL 无 WHERE 子句"""
        sql = str(self._apply())
        assert "WHERE" not in sql


class TestDaoSearch:
    @pytest.mark.asyncio
    async def test_search_splits_count_and_items(self):
        """search 先取同条件总数，再取分页列表"""
        rows = [_log_entity(1, user_id=3), _log_entity(2, user_id=3)]

        class FakeDB:
            """按语句特征返回：count 语句 → 总数，列表语句 → 行记录"""
            async def execute(self, stmt):
                if "count(" in str(stmt).lower():
                    class _Scalar:
                        def scalar(self):
                            return 2
                    return _Scalar()
                return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: rows))

        items, total = await OperationLogDAO().search(
            FakeDB(), user_id=3, module="salary",
            page=1, page_size=20,
        )
        assert total == 2
        assert len(items) == 2
        assert all(i.user_id == 3 for i in items)
