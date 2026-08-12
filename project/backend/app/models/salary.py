"""工资表 ORM 模型

包含 user_id + salary_month 联合唯一索引，total 为生成列。
支持逻辑删除（SoftDeleteMixin）与核算状态标记（is_settled）。
"""
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Computed, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, SoftDeleteMixin


class Salary(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "salaries"
    __table_args__ = (
        UniqueConstraint("user_id", "salary_month", name="uk_user_month"),
        Index("idx_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    salary_month: Mapped[str] = mapped_column(String(7), comment="工资月份 YYYY-MM")
    base_pay: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, comment="基本工资")
    bonus: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, comment="奖金")
    deduction: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, comment="扣款")
    operator_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), comment="操作人 ID")

    # 关联使用标记：已完成财务核算的工资记录禁止删除（数据安全）
    is_settled: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否已核算（已核算记录禁止删除）"
    )

    # 应发工资：数据库 STORED 生成列，ORM 声明后可读可排序可过滤，写入时自动跳过
    total: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        Computed("base_pay + bonus - deduction", persisted=True),
        comment="应发工资 = base_pay + bonus - deduction",
    )
