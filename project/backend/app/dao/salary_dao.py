"""工资数据访问层

所有查询自动注入数据范围过滤条件，防止越权。
"""
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.salary import Salary
from app.models.user import User
from app.models.role import Role
from app.services.data_scope import CurrentUser, apply_data_scope


# 运算符 → SQLAlchemy 列操作符映射（字典映射避免拼接 SQL，防注入）
_OP_MAP: dict[str, Any] = {
    "gt": lambda col, v: col > v,
    "lt": lambda col, v: col < v,
    "eq": lambda col, v: col == v,
    "gte": lambda col, v: col >= v,
    "lte": lambda col, v: col <= v,
}

# 排序字段白名单映射（避免任意字段排序）
_ORDER_FIELD_MAP: dict[str, Any] = {
    "base_pay": lambda: Salary.base_pay,
    "total": lambda: Salary.total,
    "salary_month": lambda: Salary.salary_month,
}


class SalaryDAO(BaseDAO[Salary]):
    model = Salary

    async def get_by_user_month(
        self, db: AsyncSession, user_id: int, salary_month: str
    ) -> Salary | None:
        """按用户与月份查询未删除的工资记录（联合唯一约束）

        软删除记录视为可重新录入，故查询过滤 is_deleted。
        """
        stmt = select(Salary).where(
            Salary.user_id == user_id,
            Salary.salary_month == salary_month,
            Salary.is_deleted.is_(False),
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_by_id(self, db: AsyncSession, salary_id: int) -> Salary | None:
        """按主键查询未删除记录（删除/编辑前置校验用）"""
        stmt = select(Salary).where(
            Salary.id == salary_id,
            Salary.is_deleted.is_(False),
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def soft_delete(self, db: AsyncSession, salary_id: int) -> bool:
        """逻辑删除：将记录标记为已删除（保留数据供审计追溯，不物理移除）"""
        stmt = (
            update(Salary)
            .where(Salary.id == salary_id, Salary.is_deleted.is_(False))
            .values(is_deleted=True)
        )
        result = await db.execute(stmt)
        return (result.rowcount or 0) > 0

    async def list_pending_by_month(
        self, db: AsyncSession, salary_month: str
    ) -> list[Salary]:
        """查询指定月份待核算（未删除且未核算）的工资记录"""
        stmt = (
            select(Salary)
            .where(
                Salary.salary_month == salary_month,
                Salary.is_deleted.is_(False),
                Salary.is_settled.is_(False),
            )
            .order_by(Salary.user_id)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def mark_settled(self, db: AsyncSession, ids: list[int]) -> int:
        """批量标记为已核算（仅对未删除、未核算记录生效），返回实际更新条数"""
        if not ids:
            return 0
        stmt = (
            update(Salary)
            .where(
                Salary.id.in_(ids),
                Salary.is_deleted.is_(False),
                Salary.is_settled.is_(False),
            )
            .values(is_settled=True)
        )
        result = await db.execute(stmt)
        return result.rowcount or 0

    async def list_by_department(
        self, db: AsyncSession, department: str, salary_month: str | None = None
    ) -> list[Salary]:
        """按部门查询未删除的工资（finance 角色数据范围）"""
        stmt = (
            select(Salary)
            .join(User, User.id == Salary.user_id)
            .where(User.department == department, Salary.is_deleted.is_(False))
        )
        if salary_month:
            stmt = stmt.where(Salary.salary_month == salary_month)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def list_by_user(self, db: AsyncSession, user_id: int) -> list[Salary]:
        """按用户查询未删除的工资（employee 数据范围，仅查本人）

        在数据库层按 user_id 过滤，避免 list_all + 内存过滤导致的数据缺失与性能问题。
        """
        stmt = (
            select(Salary)
            .where(Salary.user_id == user_id, Salary.is_deleted.is_(False))
            .order_by(Salary.salary_month.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    def _build_range_where(
        self, field: str | None, operator: str | None,
        value: Decimal | None, min_value: Decimal | None,
        max_value: Decimal | None,
    ) -> list:
        """构造数值范围 WHERE 子句

        单值模式与范围模式互斥（已由 Schema 校验保证），此处仅组装条件。
        field 取值来自枚举白名单，getattr 安全。
        """
        conditions = []
        if field and operator and value is not None:
            col = getattr(Salary, field)
            conditions.append(_OP_MAP[operator](col, value))
        elif min_value is not None or max_value is not None:
            # 范围模式：field 缺省时按 total 过滤
            col = getattr(Salary, field) if field else Salary.total
            if min_value is not None:
                conditions.append(col >= min_value)
            if max_value is not None:
                conditions.append(col <= max_value)
        return conditions

    def _apply_common_filters(
        self, stmt, user: CurrentUser, department: str | None,
        salary_month: str | None, range_conds: list,
    ):
        """注入数据范围 + 逻辑删除 + 月份 + 范围过滤条件（list 与 count 复用）"""
        # 软删除记录对用户不可见（数据保留仅用于审计追溯）
        stmt = stmt.where(Salary.is_deleted.is_(False))
        # department 显式传参时过滤（boss/finance 按部门筛选）
        if department:
            stmt = stmt.where(User.department == department)
        # 行级权限：finance/boss 全公司，employee 仅自身（apply_data_scope 处理）
        stmt = apply_data_scope(stmt, user, Salary.user_id)
        # 月份精确过滤
        if salary_month:
            stmt = stmt.where(Salary.salary_month == salary_month)
        # 数值范围过滤
        for cond in range_conds:
            stmt = stmt.where(cond)
        return stmt

    async def search_with_range(
        self,
        db: AsyncSession,
        user: CurrentUser,
        *,
        salary_month: str | None = None,
        department: str | None = None,
        field: str | None = None,
        operator: str | None = None,
        value: Decimal | None = None,
        min_value: Decimal | None = None,
        max_value: Decimal | None = None,
        order_field: str = "salary_month",
        order_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list, int]:
        """统一范围查询入口

        - join User + Role 一次拿到员工姓名/部门/职位
        - apply_data_scope 自动注入行级权限
        - 范围/单值/排序参数全部白名单化，避免 SQL 注入
        - 返回 (投影行列表, 总数)，总数与列表同条件
        """
        range_conds = self._build_range_where(field, operator, value, min_value, max_value)

        # 主查询：投影所需列，避免 ORM 实体加载全字段
        stmt = (
            select(
                Salary.id, Salary.user_id, Salary.salary_month,
                Salary.base_pay, Salary.bonus, Salary.deduction, Salary.total,
                Salary.operator_id, Salary.create_time, Salary.is_settled,
                User.real_name, User.department,
                Role.role_name,
            )
            .join(User, User.id == Salary.user_id, isouter=False)
            .join(Role, Role.id == User.role_id, isouter=True)
        )
        stmt = self._apply_common_filters(stmt, user, department, salary_month, range_conds)

        # 排序：白名单取列，二级排序 id 保证翻页稳定
        order_col = _ORDER_FIELD_MAP.get(order_field, lambda: Salary.salary_month)()
        stmt = stmt.order_by(
            order_col.desc() if order_dir == "desc" else order_col.asc(),
            Salary.id,
        )

        # 分页
        offset = (page - 1) * page_size
        stmt = stmt.offset(offset).limit(page_size)
        rows = (await db.execute(stmt)).all()

        # 总数查询：复用相同 where 条件（去掉排序/分页）
        count_stmt = (
            select(func.count(Salary.id))
            .select_from(Salary)
            .join(User, User.id == Salary.user_id, isouter=False)
            .join(Role, Role.id == User.role_id, isouter=True)
        )
        count_stmt = self._apply_common_filters(
            count_stmt, user, department, salary_month, range_conds
        )
        total = (await db.execute(count_stmt)).scalar() or 0

        return rows, total


salary_dao = SalaryDAO()
