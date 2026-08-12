"""系统运行日志表 ORM 模型

记录应用运行过程中的关键操作、错误信息、性能指标与用户行为，
用于日志查询分析（按时间 / 级别 / 模块 / 用户筛选）。

字段设计遵循统一日志格式规范：
时间戳（created_at，东八区）、日志级别（level）、模块名称（module）、
用户标识（user_id，可选）、请求标识（request_id）、消息（message）与详细描述（detail）。
仅 WARNING+ 级别落库（见 settings.LOG_DB_LEVEL），量小可控、便于长期保存。
"""
from datetime import datetime

from sqlalchemy import BigInteger, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SystemLog(Base):
    __tablename__ = "system_logs"
    __table_args__ = (
        Index("idx_level", "level"),
        Index("idx_module", "module"),
        Index("idx_created_time", "created_at"),
        Index("idx_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), comment="日志级别: DEBUG/INFO/WARNING/ERROR/CRITICAL")
    module: Mapped[str] = mapped_column(String(128), comment="模块名称（logger 的 name）")
    function: Mapped[str] = mapped_column(String(128), comment="函数名")
    line: Mapped[int | None] = mapped_column(Integer, default=None, comment="行号")
    request_id: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="请求标识（X-Request-ID，贯穿日志链路）"
    )
    user_id: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="用户标识（如适用）")
    message: Mapped[str] = mapped_column(String(512), comment="日志消息（敏感信息已脱敏）")
    detail: Mapped[str | None] = mapped_column(Text, default=None, comment="详细描述（异常堆栈等）")
    created_at: Mapped[datetime] = mapped_column(comment="日志时间（东八区，精确到毫秒）")
