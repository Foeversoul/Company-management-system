"""initial schema baseline

初始 schema 基线迁移：完整还原当前数据库结构（9 张表 + 全部索引），
作为 Alembic 迁移体系的新基线。

背景：
- 此前初始 schema 依赖 deploy/mysql/init/01_schema.sql 与 02_indexes.sql，
  项目使用 Base.metadata.create_all 建表，Alembic 仅存在一个孤立迁移
  add_salary_idx（其 3 个 salaries 索引已并入本基线，该迁移文件已删除）。
- 本基线合并 01_schema.sql + 02_indexes.sql（生效部分）+ add_salary_idx
  的全部结构，从空库执行 `alembic upgrade head` 即可得到与当前环境一致的结构。
- 注意：对话记录表 chat_records 不存在（记忆存于 Redis），02_indexes.sql
  中针对该表的 idx_model_type 无效，不纳入基线。

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-11
"""
from alembic import op
import sqlalchemy as sa

# 修订标识
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建完整初始 schema（9 张表，与当前数据库结构一致）"""
    bind = op.get_bind()

    # ---------- 1. 角色表 ----------
    op.create_table(
        "roles",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("role_code", sa.String(32), nullable=False, unique=True, comment="角色编码: boss/finance/employee"),
        sa.Column("role_name", sa.String(64), nullable=False, comment="角色名称"),
        sa.Column("description", sa.String(255), nullable=True, comment="角色描述"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="角色表",
    )
    op.create_index("idx_role_code", "roles", ["role_code"])

    # ---------- 2. 权限表 ----------
    op.create_table(
        "permissions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("permission_code", sa.String(64), nullable=False, unique=True, comment="权限编码"),
        sa.Column("permission_name", sa.String(128), nullable=False, comment="权限名称"),
        sa.Column("route_path", sa.String(255), nullable=False, comment="接口路径"),
        sa.Column("method", sa.Enum("GET", "POST", "PUT", "DELETE", name="http_method"), nullable=False, comment="HTTP 方法"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="权限表",
    )
    op.create_index("idx_perm_code", "permissions", ["permission_code"])

    # ---------- 3. 角色权限关联表（多对多） ----------
    op.create_table(
        "role_permissions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("role_id", sa.BigInteger, nullable=False),
        sa.Column("permission_id", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("role_id", "permission_id", name="uk_role_perm"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE", name="fk_rp_role"),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], ondelete="CASCADE", name="fk_rp_perm"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="角色权限关联表",
    )
    op.create_index("idx_role_id", "role_permissions", ["role_id"])

    # ---------- 4. 用户表 ----------
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True, comment="登录用户名"),
        sa.Column("password_hash", sa.String(255), nullable=False, comment="bcrypt 密码哈希"),
        sa.Column("role_id", sa.BigInteger, nullable=False, comment="角色 ID"),
        sa.Column("real_name", sa.String(64), nullable=False, comment="真实姓名"),
        sa.Column("department", sa.String(64), nullable=True, comment="所属部门"),
        sa.Column("status", sa.SmallInteger, nullable=False, server_default="1", comment="状态: 1启用 0禁用"),
        sa.Column("create_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="创建时间"),
        sa.Column("update_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="更新时间"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_user_role"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="用户表",
    )
    op.create_index("idx_role_id", "users", ["role_id"])
    op.create_index("idx_department", "users", ["department"])
    op.create_index("idx_status", "users", ["status"])

    # ---------- 5. 工资表（联合唯一防重复，total 为 STORED 生成列） ----------
    op.create_table(
        "salaries",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, nullable=False, comment="员工 ID"),
        sa.Column("salary_month", sa.String(7), nullable=False, comment="工资月份 YYYY-MM"),
        sa.Column("base_pay", sa.Numeric(10, 2), nullable=False, server_default="0.00", comment="基本工资"),
        sa.Column("bonus", sa.Numeric(10, 2), nullable=False, server_default="0.00", comment="奖金"),
        sa.Column("deduction", sa.Numeric(10, 2), nullable=False, server_default="0.00", comment="扣款"),
        sa.Column("total", sa.Numeric(10, 2), sa.Computed("base_pay + bonus - deduction", persisted=True), comment="应发工资 = base_pay + bonus - deduction"),
        sa.Column("operator_id", sa.BigInteger, nullable=False, comment="操作人 ID"),
        sa.Column("create_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="创建时间"),
        sa.Column("update_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="更新时间"),
        sa.UniqueConstraint("user_id", "salary_month", name="uk_user_month"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name="fk_sal_user"),
        sa.ForeignKeyConstraint(["operator_id"], ["users.id"], name="fk_sal_operator"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="工资表",
    )
    op.create_index("idx_user_id", "salaries", ["user_id"])
    op.create_index("idx_salary_month", "salaries", ["salary_month"])
    op.create_index("idx_base_pay", "salaries", ["base_pay"])
    op.create_index("idx_total", "salaries", ["total"])

    # ---------- 6. 公告表 ----------
    op.create_table(
        "announcements",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(255), nullable=False, comment="公告标题"),
        sa.Column("content", sa.Text, nullable=False, comment="公告正文"),
        sa.Column("publisher_id", sa.BigInteger, nullable=False, comment="发布人 ID"),
        sa.Column("publish_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="发布时间"),
        sa.Column("status", sa.SmallInteger, nullable=False, server_default="0", comment="状态: 0草稿 1发布 2下架"),
        sa.Column("department_scope", sa.String(255), nullable=False, server_default="all", comment="可见部门，逗号分隔或 all"),
        sa.ForeignKeyConstraint(["publisher_id"], ["users.id"], name="fk_ann_publisher"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="公告表",
    )
    op.create_index("idx_status", "announcements", ["status"])
    op.create_index("idx_publisher", "announcements", ["publisher_id"])
    op.create_index("idx_publish_time", "announcements", [sa.text("publish_time DESC")])

    # ---------- 7. 操作审计日志表 ----------
    op.create_table(
        "operation_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, nullable=False, comment="操作人 ID"),
        sa.Column("operation_type", sa.String(32), nullable=False, comment="操作类型: select/insert/update/delete"),
        sa.Column("target_table", sa.String(64), nullable=False, comment="操作目标表"),
        sa.Column("target_id", sa.BigInteger, nullable=True, comment="目标记录 ID"),
        sa.Column("before_data", sa.JSON, nullable=True, comment="操作前数据快照"),
        sa.Column("after_data", sa.JSON, nullable=True, comment="操作后数据快照"),
        sa.Column("operate_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="操作时间"),
        sa.Column("ip_address", sa.String(64), nullable=True, comment="操作 IP"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="操作审计日志表",
    )
    op.create_index("idx_user_id", "operation_logs", ["user_id"])
    op.create_index("idx_op_time", "operation_logs", ["operate_time"])
    op.create_index("idx_target", "operation_logs", ["target_table", "target_id"])
    op.create_index("idx_op_type", "operation_logs", ["operation_type"])

    # ---------- 8. AI 服务提供商配置表（单行表，id 恒为 1） ----------
    op.create_table(
        "ai_service_configs",
        sa.Column("id", sa.BigInteger, primary_key=True, comment="主键，恒为 1"),
        sa.Column("active_provider", sa.String(16), nullable=False, server_default="auto", comment="活跃 AI 提供商: auto/cloud/dify"),
        sa.Column("updated_by", sa.BigInteger, nullable=True, comment="最后更新人 ID"),
        sa.Column("updated_by_name", sa.String(64), nullable=True, comment="最后更新人姓名"),
        sa.Column("update_time", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="更新时间"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="AI 服务提供商配置表",
    )
    # 初始配置行（与 01_schema.sql 保持一致）
    op.execute(
        "INSERT INTO ai_service_configs (id, active_provider) "
        "VALUES (1, 'auto') ON DUPLICATE KEY UPDATE id = id"
    )

    # ---------- 9. AI 服务切换历史表 ----------
    op.create_table(
        "ai_service_switch_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("operator_id", sa.BigInteger, nullable=False, comment="操作人 ID"),
        sa.Column("operator_name", sa.String(64), nullable=False, comment="操作人姓名"),
        sa.Column("from_provider", sa.String(16), nullable=False, comment="切换前提供商"),
        sa.Column("to_provider", sa.String(16), nullable=False, comment="切换后提供商"),
        sa.Column("status", sa.String(16), nullable=False, comment="结果: success/failed/rolled_back"),
        sa.Column("reason", sa.String(255), nullable=True, comment="说明/失败原因"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"), comment="切换时间"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        comment="AI 服务切换历史表",
    )
    op.create_index("idx_operator", "ai_service_switch_logs", ["operator_id"])
    op.create_index("idx_time", "ai_service_switch_logs", ["created_at"])


def downgrade() -> None:
    """回滚：先解除外键约束（避免 DROP INDEX 被 FK 依赖拦截，MySQL 1553），
    再按表逆序删除全部表"""
    op.drop_constraint("fk_rp_role", "role_permissions", type_="foreignkey")
    op.drop_constraint("fk_rp_perm", "role_permissions", type_="foreignkey")
    op.drop_constraint("fk_user_role", "users", type_="foreignkey")
    op.drop_constraint("fk_sal_user", "salaries", type_="foreignkey")
    op.drop_constraint("fk_sal_operator", "salaries", type_="foreignkey")
    op.drop_constraint("fk_ann_publisher", "announcements", type_="foreignkey")

    op.drop_index("idx_time", table_name="ai_service_switch_logs")
    op.drop_index("idx_operator", table_name="ai_service_switch_logs")
    op.drop_table("ai_service_switch_logs")
    op.drop_table("ai_service_configs")
    op.drop_index("idx_op_type", table_name="operation_logs")
    op.drop_index("idx_target", table_name="operation_logs")
    op.drop_index("idx_op_time", table_name="operation_logs")
    op.drop_index("idx_user_id", table_name="operation_logs")
    op.drop_table("operation_logs")
    op.drop_index("idx_publish_time", table_name="announcements")
    op.drop_index("idx_publisher", table_name="announcements")
    op.drop_index("idx_status", table_name="announcements")
    op.drop_table("announcements")
    op.drop_index("idx_total", table_name="salaries")
    op.drop_index("idx_base_pay", table_name="salaries")
    op.drop_index("idx_salary_month", table_name="salaries")
    op.drop_index("idx_user_id", table_name="salaries")
    op.drop_table("salaries")
    op.drop_index("idx_status", table_name="users")
    op.drop_index("idx_department", table_name="users")
    op.drop_index("idx_role_id", table_name="users")
    op.drop_table("users")
    op.drop_index("idx_role_id", table_name="role_permissions")
    op.drop_table("role_permissions")
    op.drop_index("idx_perm_code", table_name="permissions")
    op.drop_table("permissions")
    op.drop_index("idx_role_code", table_name="roles")
    op.drop_table("roles")
