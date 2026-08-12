"""salary settle permission

登记工资核算权限码 salary:settle 并授权 boss/finance。
核算权限与 permission_codes.py 保持一致，支撑「按月份批量核算工资」功能。

Revision ID: 0004_salary_settle_permission
Revises: 0003_salary_soft_delete
Create Date: 2026-08-11
"""
from alembic import op

# 修订标识
revision = "0004_salary_settle_permission"
down_revision = "0003_salary_soft_delete"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """登记 salary:settle 权限并授权 boss/finance（幂等）"""
    op.execute(
        """
        INSERT INTO permissions (permission_code, permission_name, route_path, method)
        SELECT 'salary:settle', '核算工资记录', '/api/v1/salaries/settle', 'POST'
        WHERE NOT EXISTS (
            SELECT 1 FROM permissions WHERE permission_code = 'salary:settle'
        )
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE p.permission_code = 'salary:settle'
          AND r.role_code IN ('boss', 'finance')
          AND NOT EXISTS (
              SELECT 1 FROM role_permissions rp
              WHERE rp.role_id = r.id AND rp.permission_id = p.id
          )
        """
    )


def downgrade() -> None:
    """回滚：删除权限授权与权限记录"""
    op.execute(
        """
        DELETE FROM role_permissions WHERE permission_id IN (
            SELECT id FROM permissions WHERE permission_code = 'salary:settle'
        )
        """
    )
    op.execute("DELETE FROM permissions WHERE permission_code = 'salary:settle'")
