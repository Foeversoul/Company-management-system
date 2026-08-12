"""公告表 ORM 模型"""
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Index, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (
        Index("idx_status", "status"),
        Index("idx_publisher", "publisher_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), comment="公告标题")
    content: Mapped[str] = mapped_column(Text, comment="公告正文")
    publisher_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), comment="发布人 ID")
    publish_time: Mapped[datetime] = mapped_column(comment="发布时间")
    status: Mapped[int] = mapped_column(SmallInteger, default=0, comment="状态: 0草稿 1发布 2下架")
    department_scope: Mapped[str] = mapped_column(String(255), default="all", comment="可见部门，逗号分隔")
