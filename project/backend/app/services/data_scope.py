"""数据行级权限过滤

实现文档 1.2 节分级权限矩阵：
- Boss：全公司数据，无行级限制
- Finance：全公司工资数据（财务部负责全公司薪酬核算），可查看/修改
- Employee：仅自身数据

所有涉及 user_id 的查询必须经过 apply_scope()，禁止前端传参绕过。
"""
from dataclasses import dataclass

from sqlalchemy import Select


@dataclass
class CurrentUser:
    """当前请求用户上下文（从 JWT 解析）"""
    user_id: int
    role_id: int
    role_code: str  # boss / finance / employee
    department: str | None
    real_name: str


def apply_data_scope(stmt: Select, user: CurrentUser, user_id_column) -> Select:
    """对查询语句追加数据范围过滤条件

    Args:
        stmt: 原始 SQLAlchemy 查询语句
        user: 当前用户
        user_id_column: 查询中代表数据归属的 user_id 列对象

    Returns:
        追加过滤条件后的查询语句
    """
    if user.role_code == "boss":
        # Boss 无限制，查看全公司数据
        return stmt

    if user.role_code == "finance":
        # Finance 可访问全公司工资数据（部门过滤无需在 DAO 层追加）
        return stmt

    # Employee 仅可查看自身数据
    return stmt.where(user_id_column == user.user_id)


def can_access_user_data(current: CurrentUser, target_user_id: int, target_department: str | None = None) -> bool:
    """校验当前用户是否可访问目标用户的数据"""
    if current.role_code == "boss":
        return True
    if current.role_code == "finance":
        # 仅可访问本部门员工
        return current.department is not None and target_department == current.department
    # Employee 仅可访问自身
    return current.user_id == target_user_id


def can_modify_salary(current: CurrentUser) -> bool:
    """工资修改权限：仅 boss 与 finance"""
    return current.role_code in ("boss", "finance")


def can_manage_users(current: CurrentUser) -> bool:
    """用户管理权限：仅 boss"""
    return current.role_code == "boss"
