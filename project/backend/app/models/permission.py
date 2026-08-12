"""权限表 ORM 模型"""
from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    permission_code: Mapped[str] = mapped_column(String(64), unique=True, comment="权限编码")
    permission_name: Mapped[str] = mapped_column(String(128), comment="权限名称")
    route_path: Mapped[str] = mapped_column(String(255), comment="接口路径")
    method: Mapped[str] = mapped_column(
        Enum("GET", "POST", "PUT", "DELETE", name="http_method"),
        comment="HTTP 方法",
    )
