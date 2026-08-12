"""seed boss announcement:update grant

补齐 boss 与 announcement:update 的关联记录。
0007 迁移登记了 announcement:update 权限并授权 finance，但未给 boss 显式加关联
（boss 在权限校验逻辑上自动放行，功能不受影响）。本迁移补齐关联，使
角色列表的权限状态计数（permission_count）与权限配置弹窗勾选数量一致（14 项）。

Revision ID: 0008_boss_announcement_grant
Revises: 0007_role_permission_seed
Create Date: 2026-08-12
"""
from alembic import op

# 修订标识
revision = "0008_boss_announcement_grant"
down_revision = "0007_role_permission_seed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """给 boss 授权 announcement:update（幂等）"""
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE p.permission_code = 'announcement:update'
          AND r.role_code = 'boss'
          AND NOT EXISTS (
              SELECT 1 FROM role_permissions rp
              WHERE rp.role_id = r.id AND rp.permission_id = p.id
          )
        """
    )


def downgrade() -> None:
    """回滚：移除 boss 对 announcement:update 的授权"""
    op.execute(
        """
        DELETE rp FROM role_permissions rp
        JOIN roles r ON rp.role_id = r.id
        JOIN permissions p ON rp.permission_id = p.id
        WHERE r.role_code = 'boss' AND p.permission_code = 'announcement:update'
        """
    )
