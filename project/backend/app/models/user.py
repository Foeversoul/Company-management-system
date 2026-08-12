"""用户表 ORM 模型"""
from sqlalchemy import BigInteger, ForeignKey, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_role_id", "role_id"),
        Index("idx_department", "department"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, comment="登录用户名")
    password_hash: Mapped[str] = mapped_column(String(255), comment="bcrypt 密码哈希")
    role_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("roles.id"), comment="角色 ID")
    real_name: Mapped[str] = mapped_column(String(64), comment="真实姓名")
    department: Mapped[str | None] = mapped_column(String(64), default=None, comment="所属部门")
    status: Mapped[int] = mapped_column(SmallInteger, default=1, comment="状态: 1启用 0禁用")
