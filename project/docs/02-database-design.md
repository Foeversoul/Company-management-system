# 02 - 数据库设计

> 本文档描述公司权限管理系统的数据库表结构、索引策略、种子数据与数据权限规则。建表 SQL 位于 [deploy/mysql/init/01_schema.sql](../deploy/mysql/init/01_schema.sql)，Docker 启动时自动执行。

## 一、数据库概述

| 项目 | 选型 |
|------|------|
| 数据库 | MySQL 8.0 |
| 存储引擎 | InnoDB（支持事务与外键） |
| 字符集 | utf8mb4 / utf8mb4_unicode_ci（支持 emoji 与多语言） |
| 业务库 | company_auth |
| 向量库 | ChromaDB（独立服务，见 [05-rag-workflow.md](05-rag-workflow.md)） |
| 缓存 | Redis 7（会话记忆与三级缓存） |

## 二、8 张核心表

### 2.1 角色表 `roles`

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| role_code | VARCHAR(32) UNIQUE | 角色编码：boss / finance / employee |
| role_name | VARCHAR(64) | 角色名称 |
| description | VARCHAR(255) | 角色描述 |

索引：`idx_role_code (role_code)`

### 2.2 权限表 `permissions`

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| permission_code | VARCHAR(64) UNIQUE | 权限编码 |
| permission_name | VARCHAR(128) | 权限名称 |
| route_path | VARCHAR(255) | 接口路径 |
| method | ENUM | GET / POST / PUT / DELETE |

索引：`idx_perm_code (permission_code)`

### 2.3 角色权限关联表 `role_permissions`

多对多关联表，实现 RBAC 模型。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| role_id | BIGINT FK | 角色 ID → roles.id |
| permission_id | BIGINT FK | 权限 ID → permissions.id |

约束：`uk_role_perm (role_id, permission_id)` 联合唯一；外键均 `ON DELETE CASCADE`。

### 2.4 用户表 `users`

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| username | VARCHAR(64) UNIQUE | 登录用户名 |
| password_hash | VARCHAR(255) | bcrypt 密码哈希 |
| role_id | BIGINT FK | 角色 ID → roles.id |
| real_name | VARCHAR(64) | 真实姓名 |
| department | VARCHAR(64) | 所属部门 |
| status | TINYINT | 1 启用 / 0 禁用 |
| create_time / update_time | DATETIME | 时间戳 |

索引：`idx_role_id`、`idx_department`

### 2.5 工资表 `salaries` ★

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| user_id | BIGINT FK | 员工 ID → users.id |
| year_month | VARCHAR(7) | 工资月份 YYYY-MM |
| base_pay | DECIMAL(10,2) | 基本工资 |
| bonus | DECIMAL(10,2) | 奖金 |
| deduction | DECIMAL(10,2) | 扣款 |
| total | DECIMAL(10,2) GENERATED | 实发工资 = base_pay + bonus - deduction（生成列自动计算） |
| operator_id | BIGINT FK | 操作人 ID → users.id |

**关键约束**：`uk_user_month (user_id, year_month)` 联合唯一索引，防止同一员工同月重复录入。

> 生成列 `total` 由数据库自动维护，无需应用层计算，避免不一致。

### 2.6 公告表 `announcements`

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| title | VARCHAR(255) | 公告标题 |
| content | TEXT | 公告正文 |
| publisher_id | BIGINT FK | 发布人 ID → users.id |
| publish_time | DATETIME | 发布时间 |
| status | TINYINT | 0 草稿 / 1 发布 / 2 下架 |
| department_scope | VARCHAR(255) | 可见部门，逗号分隔或 `all` |

索引：`idx_status`、`idx_publisher`

### 2.7 操作审计日志表 `operation_logs` ★

记录所有 AI 触发与用户手动数据变更，支撑合规审计与回滚。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | BIGINT PK | 主键 |
| user_id | BIGINT | 操作人 ID |
| operation_type | VARCHAR(32) | select / insert / update / delete |
| target_table | VARCHAR(64) | 操作目标表 |
| target_id | BIGINT | 目标记录 ID |
| before_data | JSON | 操作前数据快照 |
| after_data | JSON | 操作后数据快照 |
| operate_time | DATETIME | 操作时间 |
| ip_address | VARCHAR(64) | 操作 IP |

索引：`idx_user_id`、`idx_op_time`、`idx_target (target_table, target_id)`

> JSON 字段存储前后快照，便于完整还原操作轨迹。

## 三、索引策略

详见 [02_indexes.sql](../deploy/mysql/init/02_indexes.sql)，核心原则：

1. **主键索引**：所有表使用 BIGINT 自增主键
2. **唯一索引**：业务唯一字段（username、role_code、permission_code、user+month）
3. **查询索引**：高频查询条件（role_id、department、status、operate_time）
4. **联合索引**：多条件查询场景（user_id+session_id、target_table+target_id）

## 四、种子数据

详见 [03_seed_data.sql](../deploy/mysql/init/03_seed_data.sql)，预置 3 角色 + 3 测试账号：

| 角色 | role_code | 用户名 | 密码 | 权限范围 |
|------|-----------|--------|------|----------|
| 老板 | boss | boss | 123456 | 全公司数据 |
| 财务 | finance | finance | 123456 | 全公司工资数据（可录入/修改） |
| 员工 | employee | employee | 123456 | 仅个人数据 |

> 密码以 bcrypt 哈希存储，明文仅用于测试。生产环境须通过 [create_admin.py](../backend/scripts/create_admin.py) 创建管理员。

## 五、数据级权限规则

[data_scope.py](../backend/app/services/data_scope.py) 的 `apply_scope()` 根据角色注入 SQL 过滤条件：

```python
# 伪代码示意
if role_code == "boss":
    # 无过滤，可查全公司
    pass
elif role_code == "finance":
    # 全公司工资数据（财务部负责全公司薪酬核算，可查看/修改）
    pass
elif role_code == "employee":
    # 仅本人
    query = query.where(Salary.user_id == current_user.user_id)
```

**强制约定**：所有涉及 `user_id` 的 DAO 查询必经 `apply_scope()`，[rbac_middleware.py](../backend/app/middlewares/rbac_middleware.py) 在中间件层做接口级权限拦截。

## 六、数据库迁移

使用 Alembic 管理表结构变更：

```bash
# 生成迁移脚本
cd backend && alembic revision --autogenerate -m "add xxx table"

# 执行迁移
alembic upgrade head

# 回滚
alembic downgrade -1
```

配置见 [backend/alembic.ini](../backend/alembic.ini) 与 [backend/alembic/env.py](../backend/alembic/env.py)。

## 七、ORM 模型映射

[backend/app/models/](../backend/app/models/) 下 8 个 ORM 文件与数据库表一一对应：

| ORM 文件 | 数据库表 |
|----------|----------|
| [user.py](../backend/app/models/user.py) | users |
| [role.py](../backend/app/models/role.py) | roles |
| [permission.py](../backend/app/models/permission.py) | permissions |
| [role_permission.py](../backend/app/models/role_permission.py) | role_permissions |
| [salary.py](../backend/app/models/salary.py) | salaries |
| [announcement.py](../backend/app/models/announcement.py) | announcements |
| [operation_log.py](../backend/app/models/operation_log.py) | operation_logs |
| [chat_record.py](../backend/app/models/chat_record.py) | chat_records |

所有模型继承 [base.py](../backend/app/models/base.py) 的 `DeclarativeBase` 与 `TimestampMixin`（自动维护 create_time / update_time）。
