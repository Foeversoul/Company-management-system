# Alembic 迁移基线补全记录

> 对应任务：项目剩余任务清单 **B2 - Alembic 迁移基线缺失**
> 完成日期：2026-08-11

## 一、问题背景

- README 声明使用 Alembic 管理数据库迁移，但 `alembic/versions/` 仅有 1 个孤立迁移 `add_salary_idx`（假设 `salaries` 表已由 `Base.metadata.create_all` 创建）；
- 初始 schema 实际依赖 `deploy/mysql/init/01_schema.sql`（9 张表）与 `02_indexes.sql`（补充索引），Alembic 无法从空库还原完整结构；
- 生产库中 **不存在 `alembic_version` 表**，迁移体系形同虚设。

## 二、迁移体系现状分析

| 项 | 现状 | 处理 |
|----|------|------|
| 迁移目录 | 仅 `add_salary_idx`（孤立，down_revision=None） | 其 3 个 salaries 索引已并入新基线，文件已删除 |
| `env.py` | 导入了不存在的 `chat_record` 模型模块（将导致 ImportError）；未导入 `ai_service` 模型 | 已修复导入列表 |
| 对话记录表 | `chat_records` 无实际表（对话记忆存于 Redis），`02_indexes.sql` 中针对它的 `idx_model_type` 无效 | 不纳入基线 |
| 现有库结构 | 9 张表 = `01_schema.sql` + `02_indexes.sql`（生效索引）+ `add_salary_idx` | 作为基线基准 |

## 三、基线迁移内容

新基线迁移：`alembic/versions/20260811_0001_initial_schema.py`（revision `0001_initial_schema`）

合并 `01_schema.sql + 02_indexes.sql（生效部分）+ add_salary_idx` 的全部结构：

| 表 | 索引 | 说明 |
|----|------|------|
| roles | `idx_role_code`（+ role_code 唯一） | 角色表 |
| permissions | `idx_perm_code`（+ permission_code 唯一） | 权限表，method 枚举 |
| role_permissions | `uk_role_perm`、`idx_role_id` | 多对多，FK 级联删除 |
| users | `idx_role_id`、`idx_department`、`idx_status`（+ username 唯一） | 用户表，含时间戳默认值 |
| salaries | `uk_user_month`、`idx_user_id`、`idx_salary_month`、`idx_base_pay`、`idx_total` | `total` 为 STORED 生成列，FK 级联 |
| announcements | `idx_status`、`idx_publisher`、`idx_publish_time`(DESC) | 公告表 |
| operation_logs | `idx_user_id`、`idx_op_time`、`idx_target`、`idx_op_type` | 审计日志，JSON 快照列 |
| ai_service_configs | PRIMARY | 单行配置，**upgrade 时插入初始行 `(1, 'auto')`** |
| ai_service_switch_logs | `idx_operator`、`idx_time` | 切换历史 |

## 四、与模型定义的差异说明

| 差异 | 说明 | 处理 |
|------|------|------|
| `users.status` / `announcements.status` 类型 | 历史 SQL 为 `TINYINT`，ORM 模型声明为 `SmallInteger`（MySQL `SMALLINT`） | 基线采用**模型定义**（`SMALLINT`），与 `create_all` 生成结果一致；`TINYINT` 为旧库遗留。值域 `TINYINT ⊂ SMALLINT`，语义完全兼容 |
| `publish_time` / `operate_time` 默认值 | 模型未声明 `server_default`，历史 SQL 有 `DEFAULT CURRENT_TIMESTAMP` | 基线保留 `DEFAULT CURRENT_TIMESTAMP`，反映现有库状态 |
| 冗余索引 `idx_role_code` / `idx_perm_code` / `idx_role_id`(role_permissions) | 模型 `__table_args__` 未声明（属历史 SQL 遗留优化） | 基线保留，与现有库结构一致 |

## 五、操作指引

```bash
# 进入 backend 目录（或容器内 /app）
# 查看当前版本
alembic current
# 升级到最新基线
alembic upgrade head
# 回滚全部
alembic downgrade base
# 基于模型自动生成新迁移（修改模型后）
alembic revision --autogenerate -m "描述"
alembic upgrade head
```

> 注意：生产库升级后**已 stamp** 到 `0001_initial_schema`，结构未改动；后续只通过 `alembic upgrade head` 演进 schema，不再依赖 `deploy/mysql/init/*.sql`（该目录仍保留用于全新部署的 Docker 初始化，二者结构一致）。

## 六、验证结果

| 验证项 | 结果 |
|--------|:----:|
| 空库 `alembic upgrade head` | ✅ 成功创建 9 表 + 全部索引 + 配置初始行 |
| 结构与正式库对比（表集合） | ✅ 完全一致 |
| 结构与正式库对比（索引集合） | ✅ 完全一致 |
| 结构与正式库对比（列定义） | ✅ 一致（仅 status 列类型 smallint/tinyint，见上文说明） |
| `alembic downgrade base` 往返 | ✅ 全部表删除，仅保留 `alembic_version` 表 |
| 正式库 `alembic current` | ✅ `0001_initial_schema (head)` |
| `alembic heads` | ✅ 唯一 head `0001_initial_schema` |
