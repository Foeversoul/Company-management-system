"""SQLAlchemy ORM 基类与公共 Mixin

提供 DeclarativeBase、时间戳 Mixin、软删除 Mixin。
"""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """所有 ORM 模型的基类"""
    pass


class TimestampMixin:
    """时间戳 Mixin：自动维护 create_time 与 update_time"""

    create_time: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), comment="创建时间"
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        comment="更新时间",
    )


class SoftDeleteMixin:
    """软删除 Mixin：通过 is_deleted 标记而非物理删除"""

    is_deleted: Mapped[bool] = mapped_column(
        default=False, comment="是否已删除"
    )
