"""audit log enhance

增强操作审计日志表：
1. 新增维度列：user_name（操作人姓名，冗余存储保证用户删除后仍可溯源）、
   module（操作模块）、result（操作结果 success/failed）、
   error_message（失败原因）、detail（操作内容摘要，人类可读）
2. 新增复合索引：module / result / (user_id, operate_time)，
   支撑按模块、结果、用户+时间的快速筛选检索

Revision ID: 0005_audit_log_enhance
Revises: 0004_salary_settle_permission
Create Date: 2026-08-11
"""
from alembic import op
import sqlalchemy as sa

# 修订标识
revision = "0005_audit_log_enhance"
down_revision = "0004_salary_settle_permission"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """operation_logs 增加审计维度列与检索索引"""
    op.add_column(
        "operation_logs",
        sa.Column("user_name", sa.String(64), nullable=True, comment="操作人姓名（冗余存储，防用户删除后无法溯源）"),
    )
    op.add_column(
        "operation_logs",
        sa.Column("module", sa.String(64), nullable=True, comment="操作模块（salary/user/role/auth/chat/system 等）"),
    )
    op.add_column(
        "operation_logs",
        sa.Column("result", sa.String(16), nullable=False, server_default="success", comment="操作结果: success/failed"),
    )
    op.add_column(
        "operation_logs",
        sa.Column("error_message", sa.Text, nullable=True, comment="失败原因（result=failed 时记录）"),
    )
    op.add_column(
        "operation_logs",
        sa.Column("detail", sa.String(512), nullable=True, comment="操作内容摘要（人类可读描述）"),
    )
    op.create_index("idx_module", "operation_logs", ["module"])
    op.create_index("idx_result", "operation_logs", ["result"])
    op.create_index("idx_user_time", "operation_logs", ["user_id", "operate_time"])


def downgrade() -> None:
    """回滚：删除索引与列"""
    op.drop_index("idx_user_time", table_name="operation_logs")
    op.drop_index("idx_result", table_name="operation_logs")
    op.drop_index("idx_module", table_name="operation_logs")
    op.drop_column("operation_logs", "detail")
    op.drop_column("operation_logs", "error_message")
    op.drop_column("operation_logs", "result")
    op.drop_column("operation_logs", "module")
    op.drop_column("operation_logs", "user_name")
