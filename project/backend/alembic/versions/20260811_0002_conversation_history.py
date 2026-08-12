"""create conversation_history table

创建 AI 对话历史记录表：持久化用户全量对话（Redis 记忆仅保留最近 5 轮上下文，
本表保存全量历史，支撑分页查询、时间筛选与审计追溯）。

Revision ID: 0002_conversation_history
Revises: 0001_initial_schema
Create Date: 2026-08-11
"""
from alembic import op
import sqlalchemy as sa

# 修订标识
revision = "0002_conversation_history"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 conversation_history 表（用户隔离 + 分页 + 时间筛选）"""
    op.create_table(
        "conversation_history",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, nullable=False, comment="所属用户 ID（隔离维度）"),
        sa.Column("session_id", sa.String(64), nullable=False, comment="对话会话 ID"),
        sa.Column("role", sa.String(16), nullable=False, comment="消息角色: user / assistant"),
        sa.Column("content", sa.Text, nullable=False, comment="消息内容（用户提问或 AI 回答）"),
        sa.Column("model_type", sa.String(16), nullable=True, comment="AI 回答使用的模型: cloud/rag"),
        sa.Column("consume_time", sa.SmallInteger, nullable=True, comment="本轮对话耗时(ms)"),
        sa.Column("fallback_used", sa.Boolean, nullable=False, server_default=sa.text("0"), comment="是否发生降级"),
        sa.Column("created_at", sa.DateTime, nullable=False, comment="创建时间（东八区，应用层写入）"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="AI 对话历史记录表",
    )
    op.create_index("idx_user_created", "conversation_history", ["user_id", "created_at"])
    op.create_index("idx_session", "conversation_history", ["session_id"])


def downgrade() -> None:
    """回滚：删除表与索引"""
    op.drop_index("idx_session", table_name="conversation_history")
    op.drop_index("idx_user_created", table_name="conversation_history")
    op.drop_table("conversation_history")
