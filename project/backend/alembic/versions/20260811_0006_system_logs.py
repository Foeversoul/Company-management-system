"""create system_logs

新增系统运行日志表 system_logs，支撑日志查询分析：
- 统一格式字段：级别 level / 模块 module / 函数 function / 行号 line /
  请求标识 request_id / 用户标识 user_id / 消息 message / 详细描述 detail / 时间 created_at
- 检索索引：level / module / created_at / (user_id, created_at)，
  支撑按级别、模块、时间、用户组合筛选与统计

Revision ID: 0006_system_logs
Revises: 0005_audit_log_enhance
Create Date: 2026-08-11
"""
from alembic import op
import sqlalchemy as sa

# 修订标识
revision = "0006_system_logs"
down_revision = "0005_audit_log_enhance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 system_logs 表及其检索索引"""
    op.create_table(
        "system_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("level", sa.String(16), nullable=False, comment="日志级别: DEBUG/INFO/WARNING/ERROR/CRITICAL"),
        sa.Column("module", sa.String(128), nullable=False, comment="模块名称（logger 的 name）"),
        sa.Column("function", sa.String(128), nullable=False, comment="函数名"),
        sa.Column("line", sa.Integer(), nullable=True, comment="行号"),
        sa.Column("request_id", sa.String(64), nullable=True, comment="请求标识（X-Request-ID）"),
        sa.Column("user_id", sa.BigInteger(), nullable=True, comment="用户标识（如适用）"),
        sa.Column("message", sa.String(512), nullable=False, comment="日志消息（敏感信息已脱敏）"),
        sa.Column("detail", sa.Text(), nullable=True, comment="详细描述（异常堆栈等）"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="日志时间（东八区）"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_level", "system_logs", ["level"])
    op.create_index("idx_module", "system_logs", ["module"])
    op.create_index("idx_created_time", "system_logs", ["created_at"])
    op.create_index("idx_user_created", "system_logs", ["user_id", "created_at"])


def downgrade() -> None:
    """回滚：删除索引与表"""
    op.drop_index("idx_user_created", table_name="system_logs")
    op.drop_index("idx_created_time", table_name="system_logs")
    op.drop_index("idx_module", table_name="system_logs")
    op.drop_index("idx_level", table_name="system_logs")
    op.drop_table("system_logs")
