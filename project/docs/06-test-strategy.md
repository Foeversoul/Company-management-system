# 06 - 测试方案

> 本文档描述项目的测试分层、测试用例分布、执行方式与质量门禁，是 CI/CD（[09 - CI/CD](09-ci-cd.md)）与各模块测试报告（11~20）的总纲。

## 一、测试分层

```
┌───────────────────────────────────────────────────┐
│  L3  UI / 端到端（浏览器交互、多服务链路）          │
│  ├─ e2e_api_test.ps1（36 断言，API 集成）          │
│  ├─ test_e2e_router.py（8 用例，AI 对话路由）      │
│  └─ UI 交互验证（浏览器脚本，核心流程）            │
├───────────────────────────────────────────────────┤
│  L2  前端组件/单元（vitest + @vue/test-utils）     │
│  └─ tests/unit/**（组件、Store、composable、utils）│
├───────────────────────────────────────────────────┤
│  L1  后端单元（pytest，97 用例）                   │
│  └─ backend/tests/**（service / router / utils）   │
└───────────────────────────────────────────────────┘
```

## 二、后端测试（pytest）

### 2.1 用例分布

| 测试文件 | 用例数 | 覆盖范围 |
|----------|:------:|----------|
| test_auth.py | 4 | 登录鉴权、Token 校验、密码校验 |
| test_rbac.py | 5 | 角色门禁、权限矩阵 |
| test_data_scope.py | 5 | 行级数据权限 |
| test_chat_router.py | 若干 | 对话路由、模型路由 |
| test_announcement.py | 9 | 公告列表/详情/创建/状态流转 |
| test_salary_service.py | 22 | 工资 Schema 边界、数据权限、审计、防重 |
| test_ai_service.py | 15 | AI 服务状态/切换事务/历史 |
| test_metrics.py | 15 | Prometheus 指标渲染、状态刷新、端点 |
| test_sql_guard.py | 若干 | SQL 注入防护 |

### 2.2 执行方式

```bash
# 容器内（backend 镜像已含依赖）
docker exec company-backend pip install -r requirements-dev.txt
docker exec company-backend pytest tests/ -q --ignore=tests/test_rag_load.py

# 覆盖率（可选）
docker exec company-backend pytest tests/ --cov=app --cov-report=html
```

> `test_rag_load.py` 为独立并发负载脚本，非 pytest 用例；运行需真实数据库。

## 三、前端测试（vitest）—— C5 交付

### 3.1 基建

| 组件 | 配置 |
|------|------|
| 运行器 | vitest ^3（jsdom 环境） |
| 挂载工具 | @vue/test-utils ^2.4 |
| 覆盖率 | @vitest/coverage-v8（text / html / lcov） |
| polyfill | `tests/setup.ts`（ResizeObserver / IntersectionObserver / matchMedia / ElMessage mock） |

### 3.2 用例分布（`frontend/tests/unit/**`）

| 文件 | 覆盖范围 |
|------|----------|
| utils/format.test.ts | 时间/金额/脱敏/截断格式化 |
| utils/validate.test.ts | 用户名/密码/手机号/月份校验 |
| utils/storage.test.ts | localStorage 封装读写与容错 |
| composables/useDebounce.test.ts | 防抖时序与 pending 状态 |
| stores/user.store.test.ts | 登录态、权限判断、登出、持久化恢复 |
| stores/aiService.store.test.ts | 状态加载、切换事务、并发保护 |
| components/ChatInput.test.ts | 输入联动、发送防抖、Enter/Shift+Enter |
| components/ModelSelector.test.ts | AI 切换器展示与最近使用加载 |
| views/AnnouncementListView.test.ts | 公告列表、状态标签、角色权限（发布/下架） |
| views/SalaryListView.test.ts | 工资列表、金额格式化、角色权限、失败兜底 |

### 3.3 执行方式

```bash
# 本机需要 node ≥ 18；无 node 环境可用 Docker：
docker run --rm -v <frontend目录>:/app -w /app node:18-alpine \
  sh -c "npm install --registry=https://registry.npmmirror.com && npm test"

# 常用命令
npm test                  # 单次运行（CI）
npm run test:watch        # 监听模式
npm run test:coverage     # 覆盖率报告（coverage/）
npm run test:report       # 生成 JUnit XML（test-results/junit.xml，CI 可集成）
```

## 四、接口集成与端到端测试

- `backend/tests/e2e_api_test.ps1`：36 条断言，覆盖公告/工资/AI 切换的权限矩阵与业务边界（纯 ASCII，兼容 GBK 控制台）。执行：`powershell -File backend/tests/e2e_api_test.ps1`。
- `backend/tests/test_e2e_router.py`：AI 对话路由端到端（E1 交付，8 用例）。验证 auto 智能路由对知识库问题走 rag、非知识库问题走 cloud。已纳入 pytest 套件，标记 `e2e`，执行：`pytest tests/test_e2e_router.py -m e2e`。
- UI 交互验证：浏览器脚本覆盖发布公告、下架、工资查询、AI 服务切换等核心流程。
- **约定**：e2e 脚本创建数据必须使用动态唯一值（如时间戳月份），避免与既有数据唯一键冲突；测试数据统一带 `E2E-`（公告标题）/ `2099+` 年份（工资月份）/ `test-`（会话 ID）特征标记，便于一键清理。

## 五、测试数据与清理

- 单元测试使用 FakeRedis / mock，不依赖真实外部服务。
- e2e/集成测试在真实库运行，遗留数据由 [cleanup_test_data.py](../backend/scripts/cleanup_test_data.py) 统一清理（E2 交付）：

```bash
# 在 backend 容器内执行
docker exec company-backend python scripts/cleanup_test_data.py --dry-run   # 预览待清理数据
docker exec company-backend python scripts/cleanup_test_data.py             # 执行清理
docker exec company-backend python scripts/cleanup_test_data.py --all-switch-logs  # 连同全部切换历史一并清理
```

- 清理范围：`announcements`（标题 `E2E-` 前缀）、`salaries`（月份 `>= 2099-01`）、关联 `operation_logs`、Redis 测试会话记忆（`chat:session/summary/rounds:test-*`）；`ai_service_switch_logs` 需显式 `--all-switch-logs` 清空（本项目切换历史均为测试/演示产生）。

## 六、质量门禁（建议 CI 强制）

1. 后端全量 pytest 通过（`--ignore=tests/test_rag_load.py`）。
2. 前端 `npm test` + `vue-tsc --noEmit` + `npm run build` 通过。
3. `docker-compose config` 校验通过。
4. 覆盖率趋势不下降（前端 ≥ 60% 目标，后端维持现有基线）。

## 七、相关文档

- [13 - 测试补全记录](13-tests-completion.md)：后端空壳测试修复
- [15 - 模块测试报告](15-c2c3c4-test-report.md)：C2/C3/C4 全量报告
- [17 - 监控验证](17-a3a4-monitoring-cleanup.md) / [19 - C5 交付](19-c5-d2-d3-delivery.md)：前端测试基建交付
