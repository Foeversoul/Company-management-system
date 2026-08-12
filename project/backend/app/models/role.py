"""角色表 ORM 模型"""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_code: Mapped[str] = mapped_column(String(32), unique=True, comment="角色编码: boss/finance/employee")
    role_name: Mapped[str] = mapped_column(String(64), comment="角色名称")
    description: Mapped[str | None] = mapped_column(String(255), default=None, comment="角色描述")
