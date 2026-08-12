"""工资模块测试（C3）

覆盖：
1. Schema 边界校验：SalaryCreate（月份格式/非负金额）、SalaryQuery（单值模式完整性、
   单值与范围互斥、min<=max）、SalaryUpdate（非负）
2. 服务层权限：employee 创建/修改被拒，boss/finance 放行
3. 创建：operator_id 注入 + 审计记录
4. 修改：目标不存在 → RESOURCE_NOT_FOUND、审计 before/after
5. 查询：数据范围在 DAO 层应用，服务层完成 Decimal→str 与分页结构转换
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.core.exceptions import BizException, ErrorCode
from app.schemas.salary import SalaryCreate, SalaryQuery, SalaryUpdate
from app.services.salary_service import (
    create_salary, delete_salary, search_salaries, settle_salaries, update_salary,
)


def _salary_row(id: int = 1, **overrides) -> SimpleNamespace:
    """构造工资查询投影行替身（search_with_range 返回的 Row 替身）"""
    data = {
        "id": id,
        "user_id": 3,
        "salary_month": "2026-08",
        "base_pay": Decimal("8000.00"),
        "bonus": Decimal("2000.00"),
        "deduction": Decimal("500.00"),
        "total": Decimal("9500.00"),
        "operator_id": 1,
        "create_time": datetime(2026, 8, 1, 9, 0, 0),
        "is_settled": False,
        "real_name": "张三",
        "department": "技术部",
        "role_name": "员工",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def _salary_entity(id: int = 1, **overrides) -> SimpleNamespace:
    """构造工资 ORM 实体替身（create/update 审计序列化用）"""
    data = {
        "id": id,
        "user_id": 3,
        "salary_month": "2026-08",
        "base_pay": Decimal("8000.00"),
        "bonus": Decimal("2000.00"),
        "deduction": Decimal("500.00"),
        "total": Decimal("9500.00"),
        "operator_id": 1,
        "is_settled": False,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


# ===== Schema 边界校验 =====
class TestSalaryCreateSchema:
    def test_valid_create(self):
        s = SalaryCreate(user_id=1, salary_month="2026-08",
                         base_pay=Decimal("8000"), bonus=Decimal("0"), deduction=Decimal("0"))
        assert s.salary_month == "2026-08"

    @pytest.mark.parametrize("month", ["2026-8", "202608", "2026/08", "abc"])
    def test_invalid_month_format(self, month):
        """月份必须为 YYYY-MM 格式"""
        with pytest.raises(ValidationError):
            SalaryCreate(user_id=1, salary_month=month)

    def test_negative_amount_rejected(self):
        """金额不允许为负"""
        with pytest.raises(ValidationError):
            SalaryCreate(user_id=1, salary_month="2026-08", base_pay=Decimal("-1"))
        with pytest.raises(ValidationError):
            SalaryCreate(user_id=1, salary_month="2026-08", deduction=Decimal("-100"))


class TestSalaryQuerySchema:
    def test_single_mode_requires_all_three(self):
        """单值模式三要素（field/operator/value）必须齐全"""
        with pytest.raises(ValidationError):
            SalaryQuery(field="total")
        with pytest.raises(ValidationError):
            SalaryQuery(field="total", operator="gt")

    def test_single_and_range_mutually_exclusive(self):
        """单值模式与范围模式互斥"""
        with pytest.raises(ValidationError):
            SalaryQuery(field="total", operator="gt", value=5000, min_value=1000)

    def test_range_min_gt_max_rejected(self):
        """范围模式下 min_value 不能大于 max_value"""
        with pytest.raises(ValidationError):
            SalaryQuery(min_value=9000, max_value=1000)

    def test_valid_single_mode(self):
        q = SalaryQuery(field="total", operator="gte", value=Decimal("6000"))
        assert q.value == Decimal("6000")

    def test_valid_range_mode(self):
        q = SalaryQuery(min_value=Decimal("3000"), max_value=Decimal("8000"))
        assert q.min_value == Decimal("3000")

    def test_invalid_operator_rejected(self):
        """非法比较运算符被枚举拒绝"""
        with pytest.raises(ValidationError):
            SalaryQuery(field="total", operator="like", value=5000)


class TestSalaryUpdateSchema:
    def test_negative_rejected(self):
        with pytest.raises(ValidationError):
            SalaryUpdate(bonus=Decimal("-1"))


# ===== 服务层：创建 =====
class TestCreateSalary:
    @pytest.mark.asyncio
    async def test_employee_forbidden(self, employee_user):
        """employee 无工资录入权限"""
        with patch(
            "app.services.salary_service.salary_dao.create",
            new=AsyncMock(),
        ) as mock_create:
            with pytest.raises(BizException) as exc:
                await create_salary(None, employee_user, {"user_id": 1})
            assert exc.value.code == ErrorCode.FORBIDDEN
            mock_create.assert_not_awaited()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("role_code", ["boss", "finance"])
    async def test_admin_create_with_operator_and_audit(self, role_code, make_user):
        """boss/finance 创建成功：注入 operator_id 并记录审计"""
        admin = make_user(role_code)
        with patch(
            "app.services.salary_service.user_dao.get_by_id",
            new=AsyncMock(return_value=_salary_entity(3)),
        ), patch(
            "app.services.salary_service.salary_dao.get_by_user_month",
            new=AsyncMock(return_value=None),
        ), patch(
            "app.services.salary_service.salary_dao.create",
            new=AsyncMock(return_value=_salary_entity(99)),
        ) as mock_create, patch(
            "app.services.salary_service.audit_service.record_operation",
            new=AsyncMock(),
        ) as mock_audit:
            result = await create_salary(None, admin, {"user_id": 3, "salary_month": "2026-08"})

            assert result == {"id": 99}
            created = mock_create.await_args.args[1]
            assert created["operator_id"] == admin.user_id
            # 审计：create 操作，after_data 为工资明细
            audit_args = mock_audit.await_args
            assert audit_args.args[1] == admin.user_id
            assert audit_args.args[2] == "create"
            assert audit_args.args[3] == "salaries"
            assert audit_args.args[6]["total"] == "9500.00"  # Decimal 已转字符串

    @pytest.mark.asyncio
    async def test_create_nonexistent_user_rejected(self, finance_user):
        """员工不存在 → PARAM_INVALID（而非外键违例 500）"""
        with patch(
            "app.services.salary_service.user_dao.get_by_id",
            new=AsyncMock(return_value=None),
        ) as mock_user, patch(
            "app.services.salary_service.salary_dao.create",
            new=AsyncMock(),
        ) as mock_create:
            with pytest.raises(BizException) as exc:
                await create_salary(
                    None, finance_user,
                    {"user_id": 999, "salary_month": "2026-08", "base_pay": 7000},
                )
            assert exc.value.code == ErrorCode.PARAM_INVALID
            mock_user.assert_awaited_once()
            mock_create.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_duplicate_month_rejected(self, finance_user):
        """同一员工同一月份重复创建 → PARAM_INVALID（而非 500 唯一键冲突）"""
        with patch(
            "app.services.salary_service.user_dao.get_by_id",
            new=AsyncMock(return_value=_salary_entity(3)),
        ), patch(
            "app.services.salary_service.salary_dao.get_by_user_month",
            new=AsyncMock(return_value=_salary_entity(5)),
        ) as mock_check, patch(
            "app.services.salary_service.salary_dao.create",
            new=AsyncMock(),
        ) as mock_create:
            with pytest.raises(BizException) as exc:
                await create_salary(
                    None, finance_user,
                    {"user_id": 3, "salary_month": "2026-08", "base_pay": 7000},
                )
            assert exc.value.code == ErrorCode.PARAM_INVALID
            mock_check.assert_awaited_once()
            mock_create.assert_not_awaited()


# ===== 服务层：修改 =====
class TestUpdateSalary:
    @pytest.mark.asyncio
    async def test_employee_forbidden(self, employee_user):
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(),
        ):
            with pytest.raises(BizException) as exc:
                await update_salary(None, employee_user, 1, {"bonus": 100})
            assert exc.value.code == ErrorCode.FORBIDDEN

    @pytest.mark.asyncio
    async def test_missing_salary_not_found(self, finance_user):
        """目标工资记录不存在 → RESOURCE_NOT_FOUND"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=None),
        ):
            with pytest.raises(BizException) as exc:
                await update_salary(None, finance_user, 999, {"bonus": 100})
            assert exc.value.code == ErrorCode.RESOURCE_NOT_FOUND

    @pytest.mark.asyncio
    async def test_settled_record_update_locked(self, finance_user):
        """核算锁定：已核算记录禁止修改 → PARAM_INVALID，update 不触发"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=_salary_entity(8, is_settled=True)),
        ), patch(
            "app.services.salary_service.salary_dao.update",
            new=AsyncMock(),
        ) as mock_update:
            with pytest.raises(BizException) as exc:
                await update_salary(None, finance_user, 8, {"bonus": Decimal("2000")})
            assert exc.value.code == ErrorCode.PARAM_INVALID
            assert "核算锁定" in exc.value.message
            mock_update.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_update_records_before_after_audit(self, finance_user):
        """更新成功：审计记录修改前后的工资明细"""
        before = _salary_entity(7, bonus=Decimal("1000.00"))
        after = _salary_entity(7, bonus=Decimal("1500.00"))
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=before),
        ) as mock_get, patch(
            "app.services.salary_service.salary_dao.update",
            new=AsyncMock(return_value=after),
        ) as mock_update, patch(
            "app.services.salary_service.audit_service.record_operation",
            new=AsyncMock(),
        ) as mock_audit:
            result = await update_salary(None, finance_user, 7, {"bonus": Decimal("1500")})

            assert result == {"id": 7}
            mock_update.assert_awaited_once_with(None, 7, {"bonus": Decimal("1500")})
            audit_args = mock_audit.await_args
            assert audit_args.args[2] == "update"
            assert audit_args.args[5]["bonus"] == "1000.00"   # before
            assert audit_args.args[6]["bonus"] == "1500.00"   # after


# ===== 服务层：查询转换 =====
class TestSearchSalaries:
    @pytest.mark.asyncio
    async def test_items_serialization_and_pagination(self, boss_user):
        """查询结果完成 Decimal→str、datetime→isoformat 转换并返回分页结构"""
        rows = [_salary_row(1), _salary_row(id=2, base_pay=Decimal("10000.00"))]
        with patch(
            "app.services.salary_service.salary_dao.search_with_range",
            new=AsyncMock(return_value=(rows, 2)),
        ) as mock_search:
            result = await search_salaries(None, boss_user, SalaryQuery(page=1, page_size=20))

            mock_search.assert_awaited_once()
            assert result.total == 2
            assert result.page == 1
            assert result.page_size == 20
            item = result.items[0]
            assert item["base_pay"] == "8000.00"          # Decimal → str
            assert item["total"] == "9500.00"
            assert item["create_time"] == "2026-08-01T09:00:00"  # datetime → iso
            assert item["real_name"] == "张三"
            assert item["role_name"] == "员工"
            # 查询参数正确透传
            call = mock_search.await_args
            assert call.kwargs["page"] == 1
            assert call.kwargs["page_size"] == 20

    @pytest.mark.asyncio
    async def test_empty_result(self, employee_user):
        """无匹配数据返回空 items 与 total=0"""
        with patch(
            "app.services.salary_service.salary_dao.search_with_range",
            new=AsyncMock(return_value=([], 0)),
        ):
            result = await search_salaries(None, employee_user, SalaryQuery())
            assert result.total == 0
            assert result.items == []


# ===== 服务层：删除（逻辑删除 + 关联使用验证 + 审计） =====
class TestDeleteSalary:
    @pytest.mark.asyncio
    async def test_employee_forbidden(self, employee_user):
        """employee 无工资删除权限，且不触发任何查询"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(),
        ) as mock_get:
            with pytest.raises(BizException) as exc:
                await delete_salary(None, employee_user, 1)
            assert exc.value.code == ErrorCode.FORBIDDEN
            mock_get.assert_not_awaited()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("role_code", ["boss", "finance"])
    async def test_delete_success_soft_delete_and_audit(self, role_code, make_user):
        """boss/finance 删除成功：逻辑删除 + 记录审计（操作人/时间/记录ID/删除前明细）"""
        admin = make_user(role_code)
        target = _salary_entity(10, is_settled=False)
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=target),
        ), patch(
            "app.services.salary_service.salary_dao.soft_delete",
            new=AsyncMock(return_value=True),
        ) as mock_soft, patch(
            "app.services.salary_service.audit_service.record_operation",
            new=AsyncMock(),
        ) as mock_audit:
            result = await delete_salary(None, admin, 10)

            assert result == {"id": 10}
            # 逻辑删除而非物理删除
            mock_soft.assert_awaited_once_with(None, 10)
            # 审计：delete 操作 + before_data 完整明细 + after 为 None
            audit_args = mock_audit.await_args
            assert audit_args.args[1] == admin.user_id
            assert audit_args.args[2] == "delete"
            assert audit_args.args[3] == "salaries"
            assert audit_args.args[4] == 10
            assert audit_args.args[5]["salary_month"] == "2026-08"
            assert audit_args.args[5]["total"] == "9500.00"
            assert audit_args.args[6] is None

    @pytest.mark.asyncio
    async def test_settled_record_rejected(self, finance_user):
        """关联使用验证：已核算（is_settled）记录禁止删除并提示具体原因"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=_salary_entity(11, is_settled=True)),
        ) as mock_get, patch(
            "app.services.salary_service.salary_dao.soft_delete",
            new=AsyncMock(),
        ) as mock_soft:
            with pytest.raises(BizException) as exc:
                await delete_salary(None, finance_user, 11)
            assert exc.value.code == ErrorCode.PARAM_INVALID
            assert "财务核算" in exc.value.message
            mock_get.assert_awaited_once()
            mock_soft.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_missing_salary_not_found(self, finance_user):
        """目标不存在（或已被删除）→ RESOURCE_NOT_FOUND，不触发软删除"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=None),
        ), patch(
            "app.services.salary_service.salary_dao.soft_delete",
            new=AsyncMock(),
        ) as mock_soft:
            with pytest.raises(BizException) as exc:
                await delete_salary(None, finance_user, 999)
            assert exc.value.code == ErrorCode.RESOURCE_NOT_FOUND
            mock_soft.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_soft_delete_race_not_found(self, finance_user):
        """并发/竞态兜底：软删除影响 0 行视为记录不存在 → RESOURCE_NOT_FOUND"""
        with patch(
            "app.services.salary_service.salary_dao.get_active_by_id",
            new=AsyncMock(return_value=_salary_entity(12)),
        ), patch(
            "app.services.salary_service.salary_dao.soft_delete",
            new=AsyncMock(return_value=False),
        ):
            with pytest.raises(BizException) as exc:
                await delete_salary(None, finance_user, 12)
            assert exc.value.code == ErrorCode.RESOURCE_NOT_FOUND


# ===== 服务层：核算（按月批量核算 + 核算后锁定） =====
class TestSettleSalary:
    @pytest.mark.asyncio
    async def test_employee_forbidden(self, employee_user):
        """employee 无工资核算权限，且不触发任何查询"""
        with patch(
            "app.services.salary_service.salary_dao.list_pending_by_month",
            new=AsyncMock(),
        ) as mock_pending:
            with pytest.raises(BizException) as exc:
                await settle_salaries(None, employee_user, "2026-08")
            assert exc.value.code == ErrorCode.FORBIDDEN
            mock_pending.assert_not_awaited()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("role_code", ["boss", "finance"])
    async def test_settle_success_batch_and_audit(self, role_code, make_user):
        """boss/finance 核算成功：批量标记已核算 + 记录审计（月份/待核算清单/核算条数）"""
        admin = make_user(role_code)
        pending = [_salary_entity(1), _salary_entity(2), _salary_entity(3)]
        with patch(
            "app.services.salary_service.salary_dao.list_pending_by_month",
            new=AsyncMock(return_value=pending),
        ) as mock_pending, patch(
            "app.services.salary_service.salary_dao.mark_settled",
            new=AsyncMock(return_value=3),
        ) as mock_settle, patch(
            "app.services.salary_service.audit_service.record_operation",
            new=AsyncMock(),
        ) as mock_audit:
            result = await settle_salaries(None, admin, "2026-08")

            assert result == {"salary_month": "2026-08", "count": 3}
            mock_pending.assert_awaited_once_with(None, "2026-08")
            mock_settle.assert_awaited_once_with(None, [1, 2, 3])
            # 审计：settle 操作 + before 为待核算清单 + after 为核算条数
            audit_args = mock_audit.await_args
            assert audit_args.args[1] == admin.user_id
            assert audit_args.args[2] == "settle"
            assert audit_args.args[3] == "salaries"
            assert audit_args.args[5]["salary_month"] == "2026-08"
            assert audit_args.args[5]["pending_ids"] == [1, 2, 3]
            assert audit_args.args[6]["settled_count"] == 3

    @pytest.mark.asyncio
    async def test_no_pending_rejected(self, finance_user):
        """当月无待核算记录（不存在/已删除/已全部核算）→ PARAM_INVALID，不触发批量更新"""
        with patch(
            "app.services.salary_service.salary_dao.list_pending_by_month",
            new=AsyncMock(return_value=[]),
        ) as mock_pending, patch(
            "app.services.salary_service.salary_dao.mark_settled",
            new=AsyncMock(),
        ) as mock_settle:
            with pytest.raises(BizException) as exc:
                await settle_salaries(None, finance_user, "2026-08")
            assert exc.value.code == ErrorCode.PARAM_INVALID
            assert "没有待核算" in exc.value.message
            mock_settle.assert_not_awaited()
