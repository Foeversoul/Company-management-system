"""seed role permission data

角色权限管理模块数据补齐：
1. 权限表补齐 announcement:update（公告状态更新接口，原静态映射已登记但 DB 缺失）
2. finance 角色补齐 user:list（工资录入选择员工）与 announcement:update 授权，
   与静态权限语义保持一致，保证切换为 DB 实时校验后无功能回归

Revision ID: 0007_role_permission_seed
Revises: 0006_system_logs
Create Date: 2026-08-12
"""
from alembic import op

# 修订标识
revision = "0007_role_permission_seed"
down_revision = "0006_system_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """补齐权限与角色授权数据"""
    # 1. 补齐权限：announcement:update（PUT /api/v1/announcements/{ann_id}/status）
    op.execute("""
        INSERT INTO permissions (permission_code, permission_name, route_path, method)
        SELECT 'announcement:update', '更新公告', '/api/v1/announcements/{ann_id}/status', 'PUT'
        WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE permission_code = 'announcement:update')
    """)
    # 2. finance 补齐 user:list 与 announcement:update 授权（幂等插入）
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.role_code = 'finance'
          AND p.permission_code IN ('user:list', 'announcement:update')
          AND NOT EXISTS (
              SELECT 1 FROM role_permissions rp
              WHERE rp.role_id = r.id AND rp.permission_id = p.id
          )
    """)


def downgrade() -> None:
    """回滚：移除 finance 新增授权并删除 announcement:update 权限"""
    op.execute("""
        DELETE rp FROM role_permissions rp
        JOIN roles r ON rp.role_id = r.id
        JOIN permissions p ON rp.permission_id = p.id
        WHERE r.role_code = 'finance'
          AND p.permission_code IN ('user:list', 'announcement:update')
    """)
    op.execute("DELETE FROM permissions WHERE permission_code = 'announcement:update'")
