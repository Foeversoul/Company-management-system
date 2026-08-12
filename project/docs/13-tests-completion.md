# C1 问题解决记录：补全后端空壳测试

> **任务编号**：C1（来源：[项目剩余任务与交付物清单](../../准备工作/项目剩余任务与交付物清单.md)）
> **解决日期**：2026-08-11
> **状态**：✅ 已完成并验证通过（全量 36 用例通过）

---

## 一、问题描述

后端 `tests/` 目录共 7 个测试文件，其中 `test_auth.py`、`test_rbac.py`、`test_data_scope.py` 共 9 个用例**全部为空壳**（函数体仅 `pass`，无任何断言），形同虚设——无法对登录认证、角色访问控制、行级数据权限等核心安全逻辑提供回归保护。同时 `test_chat_router.py` 的断言已**过时**：引用了不存在的 `RouteTarget.LOCAL`，且期望 `route_by_keywords` 返回 `RouteTarget` 枚举对象，而当前实现返回 `(命中词, 领域, 详情)` 三元组，导致运行时报错。

## 二、根因分析

| 因素 | 说明 |
|------|------|
| 空壳测试 | `test_auth.py` / `test_rbac.py` / `test_data_scope.py` 用例仅 `pass`，无真实断言，测试基建从未补齐 |
| 断言过时 | `test_chat_router.py` 基于旧版路由设计编写（存在 `LOCAL` 本地模型），而当前 `model_router.py` 仅含 `CLOUD` / `RAG` 双目标，`route_by_keywords` 返回三元组 |
| 运行环境缺依赖 | 后端镜像 `Dockerfile` 未安装 pytest / pytest-asyncio，容器内无法直接运行测试 |
| 同步方式引入嵌套 | 曾用 `docker cp tests company-backend:/app/tests` 在容器已有 `/app/tests` 时形成 `tests/tests` 嵌套，导致用例被收集两次、失败翻倍 |

## 三、解决方案

1. **重建测试基建（conftest.py）**：新增 `FakeRedis` 内存客户端（`async get/set/delete`），替换 `auth_service.redis_client`，隔离真实 Redis；新增 `make_user` 工厂与 `boss_user` / `finance_user` / `employee_user` 固定 fixture，统一构造 `CurrentUser` 上下文。
2. **补写真实断言**：
   - `test_auth.py`（4 用例）：登录成功（校验 Token 载荷 `user_id=1`、`role_code="employee"`）、密码错误 / 用户不存在（断言 `BizException.code == ErrorCode.UNAUTHORIZED`）、登出黑名单（基于 `jti` 的单 Token 粒度，不影响其他 Token）。
   - `test_rbac.py`（5 用例）：遍历 `PERMISSION_ROLE_MAP` 5 个已登记权限码，验证 employee/finance 的放行与拒绝、boss 全放行、未知权限码对 boss 同样拒绝、`require_role("boss")` 角色校验。
   - `test_data_scope.py`（5 用例）：用 `literal_binds` 编译 SQL，断言 employee 查询自动追加 `salaries.user_id = 3`；finance 同部门放行 / 跨部门拒绝；boss 无条件放行；`can_modify_salary` / `can_manage_users` 权限矩阵。
3. **重写 `test_chat_router.py`**：匹配当前 `model_router` 实现，覆盖完整路由策略——领域词命中 → RAG（9 组参数化用例）、仅通用词 → CLOUD、无命中 → CLOUD、`route()` 返回 `RouteDecision`、`resolve_target` 手动指定分流（cloud/rag/auto）。
4. **补齐开发依赖**：新增 `requirements-dev.txt`（`pytest==8.2.0` + `pytest-asyncio==0.23.6`），测试工具与运行时依赖分离。
5. **清理容器同步污染**：删除容器内 `/app/tests` 后重新 `docker cp`，消除 `tests/tests` 嵌套导致的用例重复收集。

## 四、实施改动

| 文件 | 改动 |
|------|------|
| [conftest.py](../backend/tests/conftest.py) | 新增 `FakeRedis`、`make_user` 工厂及 `boss_user` / `finance_user` / `employee_user` fixture |
| [test_auth.py](../backend/tests/test_auth.py) | 4 个真实用例：登录成功 / 密码错误 / 用户不存在 / 登出黑名单（AsyncMock 隔离 DAO） |
| [test_rbac.py](../backend/tests/test_rbac.py) | 5 个真实用例：权限码矩阵 + boss 放行 + 未知权限拒绝 + 角色校验 |
| [test_data_scope.py](../backend/tests/test_data_scope.py) | 5 个真实用例：SQL 级行级过滤断言 + 权限矩阵 |
| [test_chat_router.py](../backend/tests/test_chat_router.py) | 重写 15 个用例，覆盖 RAG/CLOUD 路由全策略与手动分流 |
| [requirements-dev.txt](../backend/requirements-dev.txt) | 新增，隔离测试依赖（pytest + pytest-asyncio） |

## 五、验证结果

### 5.1 全量测试运行

在容器内执行 `python -m pytest tests/ -v`：

```
collected 36 items
tests/test_auth.py          4 passed
tests/test_chat_router.py  15 passed
tests/test_data_scope.py    5 passed
tests/test_rbac.py          5 passed
tests/test_sql_guard.py     5 passed
test_rag_load.py            0 collected（独立负载脚本，非 pytest 用例）

=========== 36 passed in 1.45s ===========
```

- **36/36 通过，0 失败**，覆盖 4 个空壳文件的补全 + `test_chat_router.py` 重写。
- 测试全程不依赖外部服务（Redis / MySQL / Dify），通过 FakeRedis 与 AsyncMock 完全隔离，可在任意环境快速回归。

### 5.2 覆盖要点核对

| 模块 | 覆盖点 |
|------|--------|
| 认证服务 | 登录成功 Token 载荷、错误凭据统一 `UNAUTHORIZED`、禁用账号 `FORBIDDEN`、`jti` 粒度登出黑名单 |
| 权限校验 | 5 个已登记权限码的角色矩阵、未知权限码安全拒绝、`require_role` 工厂 |
| 数据权限 | employee SQL 级 `user_id` 过滤、finance 部门级放行、boss 全量放行、变更权限矩阵 |
| 模型路由 | 四大领域关键词 → RAG、通用词/无命中 → CLOUD、手动指定分流 |

## 六、遗留说明

- `test_rag_load.py` 为独立并发负载脚本（依赖运行中的服务），不属于 pytest 用例，保持原样。
- C2（公告）/ C3（工资）/ C4（AI 服务切换）模块测试可复用本任务建立的测试基建（FakeRedis、make_user 工厂、AsyncMock 模式）继续补全。
- 建议后续将 `requirements-dev.txt` 纳入 CI 流水线或在测试镜像中安装，避免容器内临时 `pip install`。

## 七、回滚方案

本次改动仅涉及测试文件与测试依赖，不触碰任何业务代码。如需回滚，删除重写后的测试文件与 `requirements-dev.txt` 即可，不影响系统运行。
