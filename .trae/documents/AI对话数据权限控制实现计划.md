# AI 对话数据权限访问控制实现计划

## Context

当前系统的 AI 对话模块仅支持"查看自己的会话历史"和"发送消息"，缺少对对话数据的导出、删除、跨用户管理等操作，且这些操作没有接入权限控制。用户希望实现基于角色的 AI 对话数据访问控制机制，确保不同权限级别的用户只能执行其权限范围内的操作（查看/导出/删除），所有权限检查事件可审计，权限不足时有明确提示。

## 权限映射矩阵

| 操作 | 权限码 | boss | finance | employee |
|------|--------|------|---------|----------|
| 查看自己会话 | `chat:history:self` | ✅ | ✅ | ✅ |
| 查看/列出他人对话 | `chat:history:others` | ✅ 全部 | ✅ 本部门 | ❌ |
| 导出自己对话 | `chat:export:self` | ✅ | ✅ | ✅ |
| 导出他人对话 | `chat:export:others` | ✅ 全部 | ✅ 本部门 | ❌ |
| 删除自己对话 | `chat:delete:self` | ✅ | ✅ | ✅ |
| 删除他人对话 | `chat:delete:others` | ✅ 全部 | ✅ 本部门 | ❌ |
| 批量管理所有用户对话 | `chat:manage:all` | ✅ | ❌ | ❌ |

行级权限（具体某条记录能否操作）由 `data_scope.can_access_user_data()` 兜底判定，复用现有 boss/finance/employee 分级规则。

## 后端实现

### 1. 新增 `app/core/permission_codes.py` — 权限码集中定义

定义 `PERMISSION_ROLE_MAP` 字典，映射权限码到所需角色列表；提供 `required_roles_for(code)` 查询函数。boss 角色在所有校验中自动放行。

### 2. 修改 `app/api/deps.py` — 实现 `require_permission`

将现有骨架 `require_permission(code)` 改为基于 `PERMISSION_ROLE_MAP` 的角色校验：boss 自动放行；非 boss 则检查 `role_code in required_roles`；不通过抛 `ForbiddenError`，消息中包含"所需角色+当前角色"。

### 3. 修改 `app/services/data_scope.py` — 新增对话权限判定函数

新增两个函数（复用现有 `can_access_user_data` 逻辑）：
- `can_access_chat_data(current, target_user_id, target_department)` — 是否可访问目标用户对话数据
- `can_manage_all_chats(current)` — 是否可批量管理所有对话（仅 boss）

### 4. 新增 `app/services/chat_permission_service.py` — 权限校验+日志统一入口

核心函数 `check_and_log(db, user, action, target_user_id, target_department, ...)`：
- 校验：自己对自己的操作放行；他人数据走 `can_access_chat_data` / `can_manage_all_chats`
- 日志：无论成功/失败都写入 `operation_log_dao.create_log`，`operation_type="permission_check"`，详情存 `after_data` JSON（含 action/result/user_role/required_roles/reason）
- 失败时抛 `ForbiddenError`，message 含具体受限操作和所需角色

### 5. 修改 `app/dao/chat_record_dao.py` — 新增查询/删除方法

新增方法：
- `list_sessions_by_user(db, user_id)` — 列出用户全部会话（去重，按最近活动排序）
- `list_by_department(db, department)` — 按部门查询对话（finance 用）
- `list_all(db)` — 查询全部对话（boss 用）
- `delete_by_session(db, session_id, user_id?)` — 删除整个会话，可选 user_id 归属过滤
- `delete_by_user(db, user_id)` — 删除某用户全部对话（批量管理用）
- `get_session_owner(db, session_id)` — 获取会话归属用户 ID 和部门（权限校验前调用）

### 6. 修改 `app/services/chat_service.py` — 新增业务方法

新增方法（均调用 `check_and_log` 做行级校验）：
- `list_sessions(db, user, target_user_id?)` — 列出会话（自己/他人由权限决定）
- `delete_session(db, user, session_id, ip?)` — 删除会话（自动区分自己/他人）
- `export_session(db, user, session_id, ip?)` — 导出会话 JSON
- `delete_user_sessions(db, user, target_user_id, ip?)` — 批量删除某用户全部会话

### 7. 修改 `app/api/v1/chat.py` — 新增 API 端点

新增 6 个端点：
| 端点 | 方法 | 路由层权限 | 行级校验 |
|------|------|------------|----------|
| `/chat/sessions` | GET | 无（仅返回自己） | — |
| `/chat/sessions/all` | GET | `require_permission("chat:history:others")` | `check_and_log("view")` |
| `/chat/sessions/{session_id}` | DELETE | 无（自动区分） | `check_and_log("delete")` |
| `/chat/export/{session_id}` | GET | 无（自动区分） | `check_and_log("export")` |
| `/chat/users/{user_id}/sessions` | DELETE | `require_permission("chat:manage:all")` | `check_and_log("manage")` |

修改现有 `GET /chat/history/{session_id}`：增加 `check_and_log("view")` 记录权限检查事件。

### 8. 修改 `app/dao/operation_log_dao.py` + `app/services/audit_service.py` + `app/api/v1/audit.py`

新增权限检查日志查询链路：
- DAO: `list_permission_checks(db, user_id?, result?, limit)` — 按 `operation_type="permission_check"` 过滤，支持按 `after_data.result` 筛选
- Service: `list_permission_check_logs(db, user, ...)` — boss 可查全部，其他仅查自己
- API: `GET /audit/permission-checks?user_id=&result=&limit=`

## 前端实现

### 1. 修改 `src/api/chat.ts` — 新增 API 方法

新增 `listSessions`、`listAllSessions`、`deleteSession`、`exportSession`、`deleteUserSessions`。

### 2. 修改 `src/api/audit.ts` — 新增权限检查日志 API

新增 `listPermissionChecks(params?)` 方法。

### 3. 新增 `src/composables/useChatPermission.ts` — 统一权限不足提示

`handleChatPermissionError(err, action)` — 捕获 403 错误，弹出 `ElMessageBox.alert` 显示"具体受限操作+所需权限等级"。

### 4. 新增 `src/components/chat/SessionList.vue` — 会话管理组件

表格展示会话列表（session_id/消息数/最后活动时间），操作列含"查看历史/导出/删除"按钮。boss/finance 额外显示"查看全部/本部门会话"切换。导出触发浏览器下载 JSON。

### 5. 修改 `src/components/chat/ChatWindow.vue` — 工具栏增加管理入口

在输入区工具栏新增"会话管理"按钮，点击弹出 `el-drawer` 包含 `SessionList` 组件。

### 6. 新增 `src/views/chat/ChatHistoryView.vue` — 对话历史浏览页

供 boss/finance 浏览他人对话历史，按用户/会话两个维度筛选，复用 `MessageBubble` 组件展示内容。路由 `meta.permission: ['boss', 'finance']`。

### 7. 修改路由配置 — 新增路由

在 `src/router/routes.ts` 新增 `/chat/history` 路由，`meta.permission: ['boss', 'finance']`。

### 8. 修改审计日志页面 — 增加权限检查日志 Tab

在 `src/views/audit/AuditLogView.vue` 增加"权限检查日志"Tab，展示操作人/操作类型/目标用户/检查结果(success/denied)/失败原因/时间/IP。

## 所有入口点覆盖

| 入口类型 | 覆盖方式 |
|----------|----------|
| 前端按钮（会话管理/删除/导出） | `usePermission` 控制按钮可见性 + 后端兜底校验 |
| API 调用 | 路由层 `require_permission` + service 层 `check_and_log` 双重校验 |
| 批量处理 | `check_and_log("manage")` 一次性校验目标用户归属 |
| AI 对话内数据操作 | 已有 `sql_guard` + `data_scope.apply_data_scope` 控制，无需新增 |
| 对话数据写入 | `_persist` 只用 token 中的 `user_id`，无越权写入风险 |

## 验证方法

1. **后端单元验证**：用 curl 测试各端点的权限控制
   - employee 调用 `GET /chat/sessions/all` → 403 + 提示所需角色
   - employee 调用 `DELETE /chat/users/{user_id}/sessions` → 403
   - finance 调用 `GET /chat/sessions/all` → 200（仅本部门）
   - boss 调用所有端点 → 200
   - employee 导出自己会话 → 200；导出他人会话 → 403

2. **审计日志验证**：
   - 执行权限不足操作后，`GET /audit/permission-checks?result=denied` 能查到对应记录
   - `after_data.reason` 包含具体受限操作和所需角色信息

3. **前端验证**：
   - 不同角色登录后，会话管理界面显示的操作按钮不同
   - 权限不足操作弹出明确提示框
   - 导出功能触发 JSON 文件下载
   - 审计日志页面"权限检查日志"Tab 正确展示

4. **主流程回归**：`/chat/send`、`/chat/stream`、`/chat/history` 行为不变
