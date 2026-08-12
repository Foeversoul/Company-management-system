"""AI 对话历史记录表 ORM 模型

持久化所有用户对话（提问 + 回答），支持分页查询与时间筛选。
- 用户隔离：所有查询强制按 user_id 过滤，不同用户数据互不可见
- 时间统一使用东八区（now_cn 显式写入），与 operation_logs 保持一致
"""
from datetime import datetime

from sqlalchemy import BigInteger, Index, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.utils.time_utils import now_cn


class ConversationHistory(Base):
    __tablename__ = "conversation_history"
    __table_args__ = (
        # 支撑"按用户分页 + 时间筛选"的高频查询
        Index("idx_user_created", "user_id", "created_at"),
        Index("idx_session", "session_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, comment="所属用户 ID（隔离维度）")
    session_id: Mapped[str] = mapped_column(String(64), comment="对话会话 ID")
    role: Mapped[str] = mapped_column(String(16), comment="消息角色: user / assistant")
    content: Mapped[str] = mapped_column(Text, comment="消息内容（用户提问或 AI 回答）")
    model_type: Mapped[str | None] = mapped_column(
        String(16), default=None, comment="AI 回答使用的模型: cloud/rag"
    )
    consume_time: Mapped[int | None] = mapped_column(
        SmallInteger, default=None, comment="本轮对话耗时(ms)，仅 assistant 记录"
    )
    fallback_used: Mapped[bool] = mapped_column(
        default=False, comment="是否发生了降级"
    )
    # 显式写入东八区时间，避免依赖 MySQL CURRENT_TIMESTAMP(UTC) 造成 8 小时偏差
    # MySQL DateTime 不存时区，统一存东八区墙上时间（naive）
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: now_cn().replace(tzinfo=None),
        comment="创建时间（东八区）",
    )
