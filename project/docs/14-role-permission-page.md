# A2 问题解决记录：角色权限管理前端页面缺失

> **任务编号**：A2（来源：[项目剩余任务与交付物清单](../../准备工作/项目剩余任务与交付物清单.md)）
> **解决日期**：2026-08-11
> **状态**：✅ 已完成并验证通过

---

## 一、问题描述

后端 `api/v1/roles.py` 虽提供了角色列表 / 权限查询 / 权限分配三个接口，但存在三重缺陷：

1. **前端无角色权限管理页面**：Boss 无法可视化配置角色权限，侧边栏菜单与路由均无入口；
2. **后端权限分配为空壳**：`role_service.assign_permissions` 仅 `raise NotImplementedError("权限分配逻辑待实现")`，分配接口实际不可用；
3. **接口缺少权限控制**：三个接口均未限定访问角色，任意登录用户（含 employee）都可调用权限查询与分配接口，存在越权风险。

此外，验证中发现 `permissions.permission_name` 历史数据为双重编码乱码（UTF-8 字节被按 Latin-1 误解码后以 utf8mb4 存储），导致权限名称在页面显示异常。

## 二、根因分析

| 因素 | 说明 |
|------|------|
| 页面缺失 | 前端 `routes.ts` / `menu.ts` 无角色权限入口，`api/role.ts` 仅封装了角色列表 |
| 后端空壳 | `assign_permissions` 为开发期占位 TODO，未实现全量替换（删旧 + 插新） |
| 越权风险 | `roles.py` 三个接口均无 `dependencies` 权限校验，与 `users.py` 的 RBAC 规范不一致 |
| 数据乱码 | `permissions` 表在早期字符集配置错误阶段写入，`permission_name` 为双重编码存储 |

## 三、解决方案

1. **后端实现权限分配**：`role_service.assign_permissions` 实现事务内全量替换——校验角色存在 → 权限 ID 去重并校验存在性 → 删除旧关联 → 批量插入新关联；`role_dao` 新增 `delete_role_permissions` / `add_role_permissions` 方法。
2. **新增全部权限列表接口**：`GET /api/v1/roles/permissions` 返回全部权限（供分配面板勾选展示）。
3. **补齐接口权限控制**（与 users.py 规范一致）：
   - `GET /roles`（角色列表）：`require_permission("user:list")`（boss / finance，用户管理页面角色下拉需要）；
   - `GET /roles/permissions`、`GET /roles/{id}/permissions`、`POST /roles/permissions`：`require_role("boss")`（权限配置专属）。
4. **前端新增页面**：`views/role/RoleListView.vue` —— 角色列表表格 + 配置权限对话框（权限按模块分组展示、组内全选/清空、勾选后全量替换保存）；`api/role.ts` 补全 `listPermissions` / `getPermissions` / `assign`；注册 `/roles` 路由与侧边栏菜单（boss 专属）。
5. **修复历史数据乱码**：对 `permissions.permission_name` 执行 `CONVERT(CAST(CONVERT(name USING latin1) AS BINARY) USING utf8mb4)` 无损还原，11 条权限名全部恢复正确中文。

## 四、实施改动

| 文件 | 改动 |
|------|------|
| [role_dao.py](../backend/app/dao/role_dao.py) | 新增 `delete_role_permissions` / `add_role_permissions`（全量替换 DAO） |
| [role_service.py](../backend/app/services/role_service.py) | 实现 `assign_permissions` 全量替换逻辑；新增 `list_permissions` |
| [roles.py](../backend/app/api/v1/roles.py) | 新增 `GET /roles/permissions`；三个接口补齐角色权限控制 |
| [role.ts](../frontend/src/api/role.ts) | 补全 `listPermissions` / `getPermissions` / `assign` |
| [RoleListView.vue](../frontend/src/views/role/RoleListView.vue) | 新增：角色列表 + 权限分配对话框 |
| [routes.ts](../frontend/src/router/routes.ts) | 注册 `/roles` 路由（boss 专属，Lock 图标） |
| [menu.ts](../frontend/src/config/menu.ts) | 新增"角色权限"菜单项（boss 专属） |
| `permissions` 表（MySQL） | `permission_name` 双重编码数据修复（latin1→utf8mb4 无损转换） |

## 五、验证结果

### 5.1 后端接口验证（curl）

```
GET  /api/v1/roles/permissions            → 200，返回 11 条权限（中文名称正确）
GET  /api/v1/roles/3/permissions          → 200，返回员工角色当前权限
POST /api/v1/roles/permissions (employee) → 403 拒绝（越权拦截生效）
POST /api/v1/roles/permissions (boss)     → 200 "权限分配成功"
POST 后 GET /api/v1/roles/3/permissions   → 分配结果正确持久化
```

- 权限矩阵校验：boss（11 项全量）/ finance（7 项）/ employee（4 项）与 seed 设计一致，登录返回的 `permissions` 数组正确。

### 5.2 前端验证（浏览器端到端）

- 侧边栏"角色权限"菜单正常显示（仅 boss 可见，finance 登录不可见管理菜单）；
- 角色列表正常渲染 3 行（总裁 / 财务 / 员工），含角色编码、描述与"配置权限"操作；
- 配置权限对话框按 5 个模块分组展示权限复选框，支持组内全选/清空，权限中文名称显示正常（乱码已修复）；
- 保存链路验证：勾选"创建工资记录"→ 保存 → 重新打开对话框确认已持久化 → 取消勾选恢复原状，全程前后端数据一致。

## 六、遗留说明

- `permissions` 表其他历史数据已一并核对无乱码；`roles` / `users` 表中文数据正常。
- 权限分配为全量替换语义，前端对话框每次保存以当前勾选状态覆盖角色全部权限，交互文案已明确提示。
- `GET /roles` 放开至 `user:list`（boss / finance）是为了用户管理页面角色下拉，权限查询与分配严格限定 boss。

## 七、回滚方案

- 后端：还原 `role_service.py` / `role_dao.py` / `roles.py` 至旧版本即可（无数据迁移依赖）。
- 前端：删除 `/roles` 路由与菜单项、移除 `RoleListView.vue`。
- 数据：若需还原 permissions 乱码状态，`UPDATE permissions SET permission_name = CONVERT(CAST(CONVERT(permission_name USING utf8mb4) AS BINARY) USING latin1)` 可反向转换（不建议）。
