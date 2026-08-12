"""工资业务服务

集成数据级权限：boss/finance 全量、employee 仅自身。
所有创建/修改操作记录操作审计（含 before/after 明细）。
"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.salary_dao import salary_dao
from app.dao.user_dao import user_dao
from app.services import audit_service
from app.services.data_scope import CurrentUser, can_modify_salary
from app.core.exceptions import BizException, ErrorCode
from app.schemas.common import PageResult


async def search_salaries(db: AsyncSession, user: CurrentUser, params) -> PageResult:
    """统一工资查询入口（支持数值范围、排序、分页）

    params 为 SalaryQuery 实例。数据范围权限在 DAO 层 apply_data_scope 自动应用。
    """
    rows, total = await salary_dao.search_with_range(
        db,
        user,
        salary_month=params.salary_month,
        department=params.department,
        field=params.field.value if params.field else None,
        operator=params.operator.value if params.operator else None,
        value=params.value,
        min_value=params.min_value,
        max_value=params.max_value,
        order_field=params.order_field.value,
        order_dir=params.order_dir.value,
        page=params.page,
        page_size=params.page_size,
    )
    items = [
        {
            "id": r.id, "user_id": r.user_id, "salary_month": r.salary_month,
            "base_pay": str(r.base_pay), "bonus": str(r.bonus),
            "deduction": str(r.deduction), "total": str(r.total),
            "operator_id": r.operator_id, "is_settled": r.is_settled,
            "create_time": r.create_time.isoformat() if r.create_time else None,
            "real_name": r.real_name or "", "department": r.department,
            "role_name": r.role_name or "",
        }
        for r in rows
    ]
    return PageResult(total=total, page=params.page, page_size=params.page_size, items=items)


async def query_salaries(
    db: AsyncSession, user: CurrentUser, salary_month: str | None = None
) -> list[dict]:
    """[已废弃] 旧工资查询接口，新代码请使用 search_salaries

    保留以兼容可能的历史调用，后续版本移除。
    """
    if user.role_code == "boss":
        salaries = await salary_dao.list_all(db, limit=100)
    elif user.role_code == "finance":
        salaries = await salary_dao.list_all(db, limit=100)
    else:
        salaries = await salary_dao.list_by_user(db, user.user_id)
    return [
        {"id": s.id, "user_id": s.user_id, "salary_month": s.salary_month,
         "base_pay": str(s.base_pay), "bonus": str(s.bonus),
         "deduction": str(s.deduction), "operator_id": s.operator_id}
        for s in salaries
    ]


async def create_salary(
    db: AsyncSession, user: CurrentUser, data: dict
) -> dict:
    """创建工资记录（仅 boss/finance），并记录审计"""
    if not can_modify_salary(user):
        raise BizException(ErrorCode.FORBIDDEN, "无工资录入权限")
    # 员工必须真实存在，避免外键违例产生 500
    employee = await user_dao.get_by_id(db, data["user_id"])
    if employee is None:
        raise BizException(ErrorCode.PARAM_INVALID, f"员工不存在: user_id={data['user_id']}")
    # 防重复：同一员工同一月份只允许一条工资记录（联合唯一约束 uk_user_month）
    existing = await salary_dao.get_by_user_month(db, data["user_id"], data["salary_month"])
    if existing is not None:
        raise BizException(ErrorCode.PARAM_INVALID, "该员工该月份工资记录已存在")
    data["operator_id"] = user.user_id
    salary = await salary_dao.create(db, data)
    # 审计：记录创建后的工资明细
    await audit_service.record_operation(
        db, user.user_id, "create", "salaries",
        salary.id, None, _serialize_salary(salary),
        user_name=user.real_name, module="salary", result="success",
        detail=f"新增工资记录：{data.get('salary_month')} 员工#{data.get('user_id')}",
    )
    return {"id": salary.id}


async def update_salary(
    db: AsyncSession, user: CurrentUser, salary_id: int, data: dict
) -> dict:
    """更新工资记录（仅 boss/finance），并记录 before/after 审计

    已核算锁定的记录禁止修改，防止核算后数据被篡改。
    """
    if not can_modify_salary(user):
        raise BizException(ErrorCode.FORBIDDEN, "无工资修改权限")
    salary = await salary_dao.get_active_by_id(db, salary_id)
    if salary is None:
        raise BizException(ErrorCode.RESOURCE_NOT_FOUND, "工资记录不存在或已删除")
    # 核算锁定校验：已核算记录禁止修改
    if salary.is_settled:
        raise BizException(
            ErrorCode.PARAM_INVALID,
            "该工资记录已核算锁定，禁止修改",
        )
    before = _serialize_salary(salary)
    updated = await salary_dao.update(db, salary_id, data)
    # 审计：记录修改前后的工资明细，确保变更可追溯
    await audit_service.record_operation(
        db, user.user_id, "update", "salaries",
        salary_id, before, _serialize_salary(updated),
        user_name=user.real_name, module="salary", result="success",
        detail=f"修改工资记录 #{salary_id}（{salary.salary_month}）",
    )
    return {"id": salary.id}


async def delete_salary(
    db: AsyncSession, user: CurrentUser, salary_id: int
) -> dict:
    """删除工资记录（仅 boss/finance，逻辑删除）

    删除前数据验证：
    - 记录必须存在且未被删除
    - 已完成财务核算（is_settled）的记录视为"已被关联使用"，禁止删除
    删除后记录审计日志（操作人 + 时间 + 记录 ID + 删除前完整明细）。
    """
    if not can_modify_salary(user):
        raise BizException(ErrorCode.FORBIDDEN, "无工资删除权限")
    salary = await salary_dao.get_active_by_id(db, salary_id)
    if salary is None:
        raise BizException(ErrorCode.RESOURCE_NOT_FOUND, "工资记录不存在或已删除")
    # 关联使用验证：已核算记录禁止删除
    if salary.is_settled:
        raise BizException(
            ErrorCode.PARAM_INVALID,
            "该工资记录已进行财务核算，已被工资条/报表关联使用，禁止删除",
        )
    before = _serialize_salary(salary)
    deleted = await salary_dao.soft_delete(db, salary_id)
    if not deleted:
        raise BizException(ErrorCode.RESOURCE_NOT_FOUND, "工资记录不存在或已删除")
    # 审计：记录删除操作及删除前完整明细（满足可追溯要求）
    await audit_service.record_operation(
        db, user.user_id, "delete", "salaries", salary_id, before, None,
        user_name=user.real_name, module="salary", result="success",
        detail=f"删除工资记录 #{salary_id}（{salary.salary_month}）",
    )
    return {"id": salary.id}


async def settle_salaries(
    db: AsyncSession, user: CurrentUser, salary_month: str
) -> dict:
    """核算指定月份的工资记录（仅 boss/finance）

    财务核算流程：将当月全部未删除、未核算的工资记录标记为已核算。
    核算后记录锁定（禁止修改/删除），保证薪酬数据在核算后不可变更。

    - 当月无待核算记录时返回业务错误，提示具体原因
    - 记录审计：操作人 + 月份 + 待核算记录 ID 列表 + 实际核算条数
    """
    if not can_modify_salary(user):
        raise BizException(ErrorCode.FORBIDDEN, "无工资核算权限")
    pending = await salary_dao.list_pending_by_month(db, salary_month)
    if not pending:
        raise BizException(
            ErrorCode.PARAM_INVALID,
            f"{salary_month} 月份没有待核算的工资记录（记录不存在、已删除或已全部核算）",
        )
    ids = [s.id for s in pending]
    settled_count = await salary_dao.mark_settled(db, ids)
    # 审计：记录核算操作及待核算记录清单（批量操作 target_id 为空）
    await audit_service.record_operation(
        db, user.user_id, "settle", "salaries",
        None,
        {"salary_month": salary_month, "pending_ids": ids, "pending_count": len(ids)},
        {"salary_month": salary_month, "settled_count": settled_count},
        user_name=user.real_name, module="salary", result="success",
        detail=f"核算 {salary_month} 月份工资：{settled_count} 条记录已锁定",
    )
    return {"salary_month": salary_month, "count": settled_count}


def _serialize_salary(salary) -> dict:
    """将工资 ORM 实体序列化为审计用的 JSON 字典（Decimal 转字符串）"""
    return {
        "user_id": salary.user_id,
        "salary_month": salary.salary_month,
        "base_pay": str(salary.base_pay),
        "bonus": str(salary.bonus),
        "deduction": str(salary.deduction),
        "total": str(salary.total),
        "operator_id": salary.operator_id,
        "is_settled": bool(getattr(salary, "is_settled", False)),
    }
