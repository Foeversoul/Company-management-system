# 04 - 安全设计

> 本文档描述公司权限管理系统的安全架构与防护措施，覆盖认证、授权、数据安全、接口防护与审计追踪。安全约定详见 [08 - 开发规范](08-development.md)。

## 一、安全总览

```
┌──────────────────────────────────────────────────────────────┐
│                      客户端（前端 SPA）                        │
│  Bearer Token 存储于 localStorage，请求头 Authorization 注入  │
└──────────────────────────┬───────────────────────────────────┘
                           │ HTTPS（生产环境强制）
┌──────────────────────────▼───────────────────────────────────┐
│                      FastAPI 网关层                           │
│  RequestID → Auth(JWT+黑名单) → RBAC → RateLimit → Audit      │
└──────────────────────────┬───────────────────────────────────┘
              ┌────────────┼────────────┬──────────────────┐
              ▼            ▼            ▼                  ▼
          MySQL8        Redis7       ChromaDB         云端 LLM
        （权限/数据）   （令牌/限流） （知识库）         （含熔断器）
```

## 二、身份认证

### 2.1 认证方式

- 登录接口 `POST /api/v1/auth/login` 校验用户名密码（密码使用 **bcrypt** 直接库哈希，非 passlib）。
- 成功签发 JWT（HS256，`access_token`），客户端携带于 `Authorization: Bearer <token>`。
- Token 黑名单存于 Redis：登出后将 Token 加入黑名单直至过期，`auth_middleware` 每次请求校验。

### 2.2 认证中间件

[app/middlewares/auth_middleware.py](../backend/app/middlewares/auth_middleware.py)：

- 白名单路径免认证：`/api/v1/auth/login`、`/api/v1/health`、`/api/v1/metrics`、`/docs`、`/openapi.json`、`/redoc`。
- 非白名单请求无 Token / Token 无效 / Token 已拉黑 → 统一返回 401（结构化错误码 `UNAUTHORIZED` / `TOKEN_INVALID`）。

## 三、授权模型

### 3.1 基于角色的访问控制（RBAC）

| 角色 | 编码 | 权限特征 |
|------|------|----------|
| 老板 | `boss` | 全量权限（`has_permission` 恒真），可管理用户/角色/权限 |
| 财务 | `finance` | 工资模块读写、公告管理、审计日志 |
| 员工 | `employee` | 仅本人工资查询、已发布公告、AI 对话 |

- 权限点集中存于 `permissions` 表，角色-权限多对多存于 `role_permissions`。
- 路由层通过 `dependencies=[Depends(require_role("boss"))]` 做角色门禁，如 [users.py](../backend/app/api/v1/users.py) / [roles.py](../backend/app/api/v1/roles.py)。
- 关键限制：**用户删除接口禁止删除当前登录账号自身**。

### 3.2 行级数据权限

- 工资数据按角色过滤：`employee` 仅可见本人记录，`finance`/`boss` 可见全公司（[salary_service.py](../backend/app/services/salary_service.py)）。
- 公告按发布状态与部门范围过滤：员工仅可见已发布公告；管理角色全量可见。

## 四、接口防护

### 4.1 分级限流（Redis 原子脚本）

- 按接口分级计数：chat（30 次/分）、read（60 次/分）、write（10 次/分），独立计数器。
- **必须使用原子 Lua 脚本**（`redis_client.eval`）一次完成计数+过期，禁止 `incr` 与 `expire` 分步执行，否则并发下可能导致永久限流。
- 超限返回 429，前端 `request.ts` 统一提示"请求过于频繁"。

### 4.2 SQL 注入防护

- ORM 层统一使用 SQLAlchemy 参数化查询，禁止字符串拼接 SQL。
- 对原生 SQL 增加 `sql_guard` 校验，阻断危险语句（详见测试 [test_sql_guard.py](../backend/tests/test_sql_guard.py)）。

### 4.3 熔断与降级（云端大模型）

- 云端 API 连续失败达阈值自动熔断（5 分钟），期间返回缓存/兜底回复，避免超时拖垮服务（[circuit_breaker.py](../backend/app/services/circuit_breaker.py)）。
- 熔断状态通过 Prometheus Gauge `circuit_breaker_open` 暴露，供监控告警。

## 五、数据安全

| 项目 | 措施 |
|------|------|
| 存储编码 | 全链路 utf8mb4（MySQL 配置 `--character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci`），杜绝乱码与双重编码 |
| 密码存储 | bcrypt 加盐哈希，数据库不存明文 |
| 连接保护 | Redis 强制 `requirepass`；MySQL 专用账号最小权限 |
| 传输安全 | 生产环境 Nginx 强制 HTTPS；后端 CORS 白名单限定来源 |

## 六、审计追踪

- `operation_log` 表记录敏感写操作（创建/更新/删除），含操作人、请求参数 before/after、IP 与耗时。
- `switch_log` 表记录 AI 服务切换历史（操作人、源/目标提供商、结果），时间戳统一使用 `now_cn()`（东八区），避免与 MySQL `CURRENT_TIMESTAMP`（UTC）混用造成 8 小时偏差。
- 审计中间件仅对写操作且有登录用户时落库，避免对健康检查等无意义请求产生噪音。

## 七、安全编码约定（补充）

1. 响应统一走 `UTF8JSONResponse`（charset=utf-8），覆盖默认响应、异常处理与中间件错误响应，防止中文乱码。
2. 前端 API 路径禁止重复 `/api` 前缀（`baseURL` 已含 `/api`）。
3. 404 路由降级聚合标签（metrics），防止动态路径膨胀标签基数。
4. 密码校验直接使用 bcrypt 库（passlib 与 bcrypt 4.1+ 不兼容）。

## 八、相关文档

- [03 - API 规范](03-api-specification.md)：接口鉴权与错误码约定
- [06 - 测试方案](06-test-strategy.md)：安全相关测试用例
- [11 - 限流修复](11-rate-limit-fix.md)：分级限流实现记录
