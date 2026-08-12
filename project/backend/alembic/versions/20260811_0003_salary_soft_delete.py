"""salary soft delete & settle flag

工资表支持逻辑删除与核算状态标记：
1. is_deleted：软删除标记（数据安全，删除后仍保留记录供审计追溯）
2. is_settled：已核算标记（关联使用验证：已完成财务核算的记录禁止删除）
3. 登记 salary:delete 权限码并授权 boss/finance（与 permission_codes.py 保持一致）

Revision ID: 0003_salary_soft_delete
Revises: 0002_conversation_history
Create Date: 2026-08-11
"""
from alembic import op
import sqlalchemy as sa

# 修订标识
revision = "0003_salary_soft_delete"
down_revision = "0002_conversation_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """salaries 增加软删除与核算标记字段 + 登记 salary:delete 权限"""
    op.add_column(
        "salaries",
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("0"), comment="是否已删除"),
    )
    op.add_column(
        "salaries",
        sa.Column("is_settled", sa.Boolean, nullable=False, server_default=sa.text("0"), comment="是否已核算（已核算记录禁止删除）"),
    )

    # 登记权限码（幂等：仅当不存在时插入）
    op.execute(
        """
        INSERT INTO permissions (permission_code, permission_name, route_path, method)
        SELECT 'salary:delete', '删除工资记录', '/api/v1/salaries/{salary_id}', 'DELETE'
        WHERE NOT EXISTS (
            SELECT 1 FROM permissions WHERE permission_code = 'salary:delete'
        )
        """
    )
    # 授权 boss/finance（幂等：uk_role_perm 唯一约束保护）
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE p.permission_code = 'salary:delete'
          AND r.role_code IN ('boss', 'finance')
          AND NOT EXISTS (
              SELECT 1 FROM role_permissions rp
              WHERE rp.role_id = r.id AND rp.permission_id = p.id
          )
        """
    )


def downgrade() -> None:
    """回滚：删除权限授权与字段"""
    op.execute(
        """
        DELETE FROM role_permissions WHERE permission_id IN (
            SELECT id FROM permissions WHERE permission_code = 'salary:delete'
        )
        """
    )
    op.execute("DELETE FROM permissions WHERE permission_code = 'salary:delete'")
    op.drop_column("salaries", "is_settled")
    op.drop_column("salaries", "is_deleted")
