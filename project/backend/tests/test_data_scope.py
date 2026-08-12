"""数据级权限测试

覆盖 apply_data_scope（行级过滤）与 can_access_user_data 等判定函数：
- employee 仅可查看自身数据（查询自动追加 user_id 条件）
- finance 可查看全公司工资数据（但按部门访问他人数据受限）
- boss 无行级限制
"""
from sqlalchemy import Column, Integer, MetaData, Table, select

from app.services.data_scope import (
    apply_data_scope,
    can_access_user_data,
    can_manage_users,
    can_modify_salary,
)


def _build_salary_query():
    """构造 salaries 表查询语句与其 user_id 列"""
    table = Table("salaries", MetaData(), Column("user_id", Integer))
    return select(table.c.user_id), table.c.user_id


def _compile_sql(stmt) -> str:
    """将语句编译为带字面量的 SQL 文本，便于断言过滤条件"""
    return str(stmt.compile(compile_kwargs={"literal_binds": True}))


def test_employee_can_only_see_own_salary(employee_user):
    """员工查询工资时自动追加 user_id 过滤条件"""
    stmt, user_id_col = _build_salary_query()
    scoped = apply_data_scope(stmt, employee_user, user_id_col)

    sql = _compile_sql(scoped)
    assert f"{user_id_col.key} = {employee_user.user_id}" in sql
    # 仅保留自身条件，未放行全表
    assert "salaries.user_id = 3" in sql


def test_finance_can_see_department_salary(finance_user):
    """财务查询工资不追加行级过滤（全公司工资数据）"""
    stmt, user_id_col = _build_salary_query()
    scoped = apply_data_scope(stmt, finance_user, user_id_col)

    # 返回原语句，未追加任何过滤
    assert scoped is stmt

    # 部门数据访问：同部门允许，跨部门拒绝
    assert can_access_user_data(finance_user, 1, target_department="财务部") is True
    assert can_access_user_data(finance_user, 2, target_department="技术部") is False
    # 财务无部门信息时无法访问他人数据
    from app.services.data_scope import CurrentUser

    no_dept = CurrentUser(1, 2, "finance", None, "无部门财务")
    assert can_access_user_data(no_dept, 3, target_department="技术部") is False


def test_boss_can_see_all_salary(boss_user):
    """Boss 无行级限制，可访问任意用户数据"""
    stmt, user_id_col = _build_salary_query()
    scoped = apply_data_scope(stmt, boss_user, user_id_col)

    assert scoped is stmt
    assert can_access_user_data(boss_user, 999, target_department="任意部门") is True


def test_employee_cannot_access_others_data(employee_user):
    """员工仅可访问自身数据，访问他人被拒"""
    assert can_access_user_data(employee_user, 3, target_department="技术部") is True
    assert can_access_user_data(employee_user, 4, target_department="技术部") is False
    # 跨部门访问同样拒绝
    assert can_access_user_data(employee_user, 1, target_department="财务部") is False


def test_modify_and_manage_permissions(employee_user, finance_user, boss_user):
    """工资修改与用户管理权限矩阵"""
    # 工资修改：boss / finance 允许，employee 拒绝
    assert can_modify_salary(boss_user) is True
    assert can_modify_salary(finance_user) is True
    assert can_modify_salary(employee_user) is False
    # 用户管理：仅 boss
    assert can_manage_users(boss_user) is True
    assert can_manage_users(finance_user) is False
    assert can_manage_users(employee_user) is False
