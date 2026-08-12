"""操作审计日志表 ORM 模型

记录所有数据变更（增删改查）、系统配置变更、权限调整等关键操作，支持全链路追溯。
每条日志包含操作人（ID+姓名）、操作时间（精确到秒）、操作模块、操作类型、
操作内容、操作结果（成功/失败）及失败原因。
"""
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Index, String, Text
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OperationLog(Base):
    __tablename__ = "operation_logs"
    __table_args__ = (
        Index("idx_user_id", "user_id"),
        Index("idx_op_time", "operate_time"),
        Index("idx_target", "target_table", "target_id"),
        Index("idx_module", "module"),
        Index("idx_result", "result"),
        Index("idx_user_time", "user_id", "operate_time"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, comment="操作人 ID")
    user_name: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="操作人姓名（冗余存储，防用户删除后无法溯源）"
    )
    operation_type: Mapped[str] = mapped_column(
        String(32), comment="操作类型: create/update/delete/select/check"
    )
    target_table: Mapped[str] = mapped_column(String(64), comment="操作目标表/模块资源")
    target_id: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="目标记录 ID")
    module: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="操作模块（salary/user/role/auth/chat/system 等）"
    )
    result: Mapped[str] = mapped_column(
        String(16), default="success", comment="操作结果: success/failed"
    )
    error_message: Mapped[str | None] = mapped_column(
        Text, default=None, comment="失败原因（result=failed 时记录）"
    )
    detail: Mapped[str | None] = mapped_column(
        String(512), default=None, comment="操作内容摘要（人类可读描述）"
    )
    before_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None, comment="操作前快照")
    after_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None, comment="操作后快照")
    operate_time: Mapped[datetime] = mapped_column(comment="操作时间（东八区，精确到秒）")
    ip_address: Mapped[str | None] = mapped_column(String(64), default=None, comment="操作 IP")
