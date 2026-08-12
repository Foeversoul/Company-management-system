"""AI 服务提供商配置与切换历史 ORM 模型

对应表 ai_service_configs（单行配置）与 ai_service_switch_logs（切换历史）。
"""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AIServiceConfig(Base):
    """AI 服务提供商配置（单行表，id 恒为 1）"""

    __tablename__ = "ai_service_configs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="主键，恒为 1")
    active_provider: Mapped[str] = mapped_column(
        String(16), default="auto", comment="活跃 AI 提供商: auto/cloud/dify"
    )
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger, default=None, comment="最后更新人 ID"
    )
    updated_by_name: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="最后更新人姓名"
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), comment="更新时间"
    )


class AIServiceSwitchLog(Base):
    """AI 服务切换历史"""

    __tablename__ = "ai_service_switch_logs"
    __table_args__ = (
        Index("idx_operator", "operator_id"),
        Index("idx_time", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    operator_id: Mapped[int] = mapped_column(BigInteger, comment="操作人 ID")
    operator_name: Mapped[str] = mapped_column(String(64), comment="操作人姓名")
    from_provider: Mapped[str] = mapped_column(String(16), comment="切换前提供商")
    to_provider: Mapped[str] = mapped_column(String(16), comment="切换后提供商")
    status: Mapped[str] = mapped_column(
        String(16), comment="结果: success/failed/rolled_back"
    )
    reason: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="说明/失败原因"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), comment="切换时间"
    )
