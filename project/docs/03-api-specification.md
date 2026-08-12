# 03 - API 接口规范

> 本文档定义公司权限管理系统后端 RESTful API 规范，包括统一响应格式、认证机制、各模块接口清单。路由文件位于 [backend/app/api/v1/](../backend/app/api/v1/)。

## 一、通用规范

### 1.1 基础信息

| 项目 | 值 |
|------|-----|
| Base URL | `/api/v1` |
| 协议 | HTTP/HTTPS |
| 数据格式 | application/json |
| 字符编码 | UTF-8 |
| API 文档 | http://localhost:8000/docs（FastAPI 自动生成） |

### 1.2 统一响应格式

所有接口返回 [response.py](../backend/app/core/response.py) 定义的统一结构：

```json
{
  "code": 0,
  "message": "success",
  "data": { ... }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| code | int | 0 成功，非 0 失败（错误码见 [exceptions.py](../backend/app/core/exceptions.py)） |
| message | string | 描述信息 |
| data | object/array/null | 业务数据 |

### 1.3 分页响应

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "items": [...],
    "total": 100,
    "page": 1,
    "page_size": 20
  }
}
```

### 1.4 错误码定义

| code | HTTP Status | 说明 |
|------|-------------|------|
| 0 | 200 | 成功 |
| 1001 | 401 | 未认证 / Token 失效 |
| 1002 | 403 | 无权限 |
| 1003 | 404 | 资源不存在 |
| 2001 | 400 | 参数校验失败 |
| 3001 | 429 | 限流触发 |
| 4001 | 400 | Prompt 注入检测失败 |
| 4002 | 400 | SQL 安全校验失败 |
| 5000 | 500 | 服务器内部错误 |

## 二、认证机制

### 2.1 JWT 认证流程

1. `POST /api/v1/auth/login` 提交用户名密码
2. 后端 [auth_service.py](../backend/app/services/auth_service.py) 校验 bcrypt 哈希
3. 签发 JWT Token（[security.py](../backend/app/core/security.py)），有效期 24h
4. 后续请求 Header 携带：`Authorization: Bearer <token>`
5. [auth_middleware.py](../backend/app/middlewares/auth_middleware.py) 解析 Token 并注入当前用户

### 2.2 权限校验

- **接口级**：[rbac_middleware.py](../backend/app/middlewares/rbac_middleware.py) 根据路由路径 + HTTP 方法校验角色权限
- **数据级**：[data_scope.py](../backend/app/services/data_scope.py) 在 DAO 层注入数据过滤条件

### 2.3 依赖注入

[deps.py](../backend/app/api/v1/deps.py) 提供公共依赖：

```python
async def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    """解析 Token 返回当前用户"""

async def get_db() -> AsyncSession:
    """获取数据库会话"""
```

## 三、接口清单

### 3.1 认证模块 [auth.py](../backend/app/api/v1/auth.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| POST | /auth/login | 登录获取 Token | 公开 |
| POST | /auth/logout | 登出 | 已认证 |
| GET | /auth/me | 获取当前用户信息 | 已认证 |
| POST | /auth/refresh | 刷新 Token | 已认证 |

### 3.2 用户模块 [users.py](../backend/app/api/v1/users.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /users | 用户列表（分页） | boss |
| GET | /users/{id} | 用户详情 | boss / 本人 |
| POST | /users | 创建用户 | boss |
| PUT | /users/{id} | 更新用户 | boss |
| DELETE | /users/{id} | 删除用户 | boss |

### 3.3 角色模块 [roles.py](../backend/app/api/v1/roles.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /roles | 角色列表 | 已认证 |
| GET | /roles/{id} | 角色详情（含权限） | 已认证 |
| POST | /roles | 创建角色 | boss |
| PUT | /roles/{id} | 更新角色权限 | boss |

### 3.4 工资模块 [salaries.py](../backend/app/api/v1/salaries.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /salaries | 工资列表（分页 + 数据权限过滤） | boss / finance |
| GET | /salaries/{id} | 工资详情 | boss / finance / 本人 |
| POST | /salaries | 录入工资 | finance |
| PUT | /salaries/{id} | 修改工资 | finance |
| DELETE | /salaries/{id} | 删除工资 | boss |

> 所有查询经 `data_scope.apply_scope()` 注入数据权限过滤。

### 3.5 公告模块 [announcements.py](../backend/app/api/v1/announcements.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /announcements | 公告列表（按 department_scope 过滤） | 已认证 |
| GET | /announcements/{id} | 公告详情 | 已认证 |
| POST | /announcements | 发布公告 | boss |
| PUT | /announcements/{id} | 修改公告 | boss |
| DELETE | /announcements/{id} | 删除公告 | boss |

### 3.6 对话模块 [chat.py](../backend/app/api/v1/chat.py) ★

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| POST | /chat/send | 对话（非流式） | 已认证 |
| POST | /chat/stream | 对话（SSE 流式） | 已认证 |
| GET | /chat/models | 获取可用模型列表 | 已认证 |

**对话请求体**：

```json
{
  "session_id": "sess_xxx",
  "message": "查一下技术部张三2026年3月的工资",
  "force_model": "auto"
}
```

**对话响应体**：

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "answer": "张三2026年3月工资如下：...",
    "model_type": "cloud",
    "structured_data": {
      "operation_type": "select",
      "target_table": "salaries",
      "conditions": "department='技术部' AND real_name='张三' AND year_month='2026-03'"
    },
    "sources": [],
    "consume_time": 320
  }
}
```

**SSE 流式格式**：

```
data: {"chunk": "张"}

data: {"chunk": "三"}

data: [DONE]
```

### 3.7 审计模块 [audit.py](../backend/app/api/v1/audit.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /audit/logs | 操作日志列表（分页） | boss |
| GET | /audit/logs/{id} | 日志详情（含前后快照） | boss |
| GET | /audit/chat-records | 对话记录列表 | boss |

### 3.8 健康检查 [health.py](../backend/app/api/v1/health.py)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /health | 服务健康检查 | 公开 |
| GET | /health/ready | 就绪检查（含 DB/Redis/ChromaDB 连通性） | 公开 |

## 四、限流策略

[rate_limit_middleware.py](../backend/app/middlewares/rate_limit_middleware.py) 基于 Redis 实现令牌桶限流：

| 用户类型 | 限制 |
|----------|------|
| 普通用户 | 20 次/分钟 |
| AI 对话接口 | 10 次/分钟 |

超限返回 `code=3001`，HTTP 429。

## 五、安全约定

1. **SQL 注入防护**：所有数据库操作使用 SQLAlchemy 参数化查询，[sql_guard.py](../backend/app/services/sql_guard.py) 对 AI 生成的 SQL 二次校验
2. **Prompt 注入检测**：[prompt_guard.py](../backend/app/services/prompt_guard.py) 检测恶意指令注入
3. **敏感数据脱敏**：[mask.py](../backend/app/utils/mask.py) 对手机号、身份证、工资等字段脱敏
4. **操作审计**：[audit_middleware.py](../backend/app/middlewares/audit_middleware.py) 记录所有写操作到 operation_logs
5. **HTTPS**：生产环境通过 Nginx 强制 HTTPS

## 六、路由聚合

[router.py](../backend/app/api/v1/router.py) 聚合所有子路由并挂载到 `/api/v1` 前缀，[main.py](../backend/app/main.py) 注册到 FastAPI 实例。
