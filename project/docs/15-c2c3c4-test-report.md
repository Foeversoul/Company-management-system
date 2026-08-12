# C2/C3/C4 模块全面功能测试报告

## 一、概述

| 项目 | 内容 |
|------|------|
| 测试对象 | C2 公告模块、C3 工资模块、C4 AI 服务切换模块 |
| 测试目标 | 验证核心功能完整性与正确性、边界条件、异常场景、UI 交互、模块间数据流转一致性 |
| 测试时间 | 2026-08-11 |
| 测试环境 | Windows 主机 + Docker（MySQL 8.0 / Redis 7 / ChromaDB / FastAPI / Nginx 前端） |
| 前端地址 | http://localhost:8080 |
| 后端地址 | http://localhost:8000（OpenAPI: /docs） |
| 测试账号 | boss（杨总）/ finance（李总）/ employee（张三），密码均 `123456` |

## 二、测试策略与执行层级

采用三层递进测试策略，逐层验证、互为印证：

1. **单元测试（pytest + pytest-asyncio，FakeRedis 隔离）**：验证服务层/Schema 层的权限、边界校验、事务与审计逻辑；
2. **API 集成测试（e2e_api_test.ps1，真实 HTTP + 真实 DB/Redis）**：验证权限矩阵、边界/异常 HTTP 语义、模块间数据流转一致性；
3. **UI 交互测试（真实浏览器自动化）**：验证页面元素可见性、操作流程、权限路由与前端拦截。

## 三、测试执行统计

| 层级 | C2 公告 | C3 工资 | C4 AI 服务 | 小计 |
|------|:------:|:------:|:------:|:----:|
| 单元测试 | 9 | 22 | 15 | 46 |
| API 集成测试 | 12 | 17 | 7 | 36 |
| UI 交互测试 | — | — | — | 25 |
| **合计** | | | | **107** |

**最终结果：107 / 107 通过，通过率 100%**

```
单元测试：82 passed in 1.72s
API 集成：PASS: 36  FAIL: 0  → RESULT: ALL PASSED (100%)
UI 交互：25 PASS / 0 FAIL
```

---

## 四、C2 公告模块测试

### 4.1 单元测试（`tests/test_announcement.py`，9 条全通过）

| 用例 ID | 用例名称 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|----------|----------|----------|----------|:----:|
| ANN-U1 | 员工列表仅可见已发布且部门可见的公告 | mock `list_visible`，employee 调 `list_announcements` | 调用 `list_visible(dept, status=1)`，返回结构正确 | 与预期一致 | PASS |
| ANN-U2 | 管理角色（boss/finance）列表返回全部含草稿 | 参数化 boss/finance 调 `list_announcements` | 调 `list_all` 且不调 `list_visible` | 与预期一致 | PASS |
| ANN-U3 | 详情查询：存在的公告返回详情 | 调 `get_announcement` | 返回公告详情字段 | 与预期一致 | PASS |
| ANN-U4 | 详情查询：不存在的公告返回 None | 调 `get_announcement`（mock 返回 None） | 返回 None | 与预期一致 | PASS |
| ANN-U5 | 创建公告自动注入发布人与发布时间 | 调 `create_announcement` | `publisher_id`/`publish_time` 自动填充 | 与预期一致 | PASS |
| ANN-U6 | 创建公告尊重显式 status=0（草稿） | 传 status=0 创建 | 状态保持 0 | 与预期一致 | PASS |
| ANN-U7 | 状态变更成功返回 id 与 status | 调 `update_status` | 返回 `{"id","status"}` | 与预期一致 | PASS |
| ANN-U8 | 状态变更目标不存在返回 None | 调 `update_status`（mock 返回 None） | 返回 None | 与预期一致 | PASS |

### 4.2 API 集成测试（ANN-01 ~ ANN-12，12 条全通过）

| 用例 ID | 验证点 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|--------|----------|----------|----------|:----:|
| ANN-01 | 权限矩阵：employee 创建公告 | employee token POST /announcements | 403 | HTTP 403 | PASS |
| ANN-02 | 权限矩阵：finance 创建公告 | finance token POST /announcements（部门定向财务部） | 200 且返回 id | HTTP 200 id=10 | PASS |
| ANN-03 | 权限矩阵：employee 变更状态 | employee PUT /announcements/{id}/status | 403 | HTTP 403 | PASS |
| ANN-04 | 权限矩阵：boss 下架公告 | boss PUT status=2 | 200 且 status=2 | HTTP 200 | PASS |
| ANN-05 | 边界：标题超长（260 字符） | boss POST 超长标题 | 422 | HTTP 422 | PASS |
| ANN-06 | 边界：状态越界（status=5） | boss POST status=5 | 422 | HTTP 422 | PASS |
| ANN-07 | 行级可见性：员工不可见财务部定向公告 | employee GET /announcements 检查 id | 列表不含该公告 id | 未包含 | PASS |
| ANN-08 | 行级可见性：finance 可见财务部公告 | finance GET /announcements 检查 id | 列表包含该公告 id | 已包含 | PASS |
| ANN-09 | 详情：存在的公告返回内容 | employee GET /announcements/{id} | 200 且 content 正确 | 与预期一致 | PASS |
| ANN-10 | 异常：详情不存在返回空 | GET /announcements/9999999 | 200 且 data=null | 与预期一致 | PASS |
| ANN-11 | 数据流转：下架后员工列表隐藏 | 下架后再 GET 员工列表 | 列表不再包含 | 已隐藏 | PASS |
| ANN-12 | 数据流转：boss 可见含下架公告 | boss GET /announcements | 列表包含下架公告 | 已包含 | PASS |

### 4.3 UI 交互测试（见第七节 B 组用例）

---

## 五、C3 工资模块测试

### 5.1 单元测试（`tests/test_salary_service.py`，22 条全通过）

| 用例 ID | 用例名称 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|----------|----------|----------|----------|:----:|
| SAL-U1 | 合法创建数据通过校验 | `SalaryCreate(user_id, "2026-08", ...)` | 校验通过 | 通过 | PASS |
| SAL-U2~5 | 月份格式边界 | 参数化 `"2026-8" / "202608" / "2026/08" / "abc"` | 均 ValidationError | 均拒绝 | PASS |
| SAL-U6 | 负数金额拒绝 | base_pay=-1 / deduction=-100 | ValidationError | 拒绝 | PASS |
| SAL-U7 | 单值模式三要素必须齐全 | 仅 field / field+operator | ValidationError | 拒绝 | PASS |
| SAL-U8 | 单值模式与范围模式互斥 | field+operator+value+min_value 同时给出 | ValidationError | 拒绝 | PASS |
| SAL-U9 | 范围模式 min>max 拒绝 | min_value=9000, max_value=1000 | ValidationError | 拒绝 | PASS |
| SAL-U10 | 合法单值模式 | field=total, operator=gte, value=6000 | 校验通过 | 通过 | PASS |
| SAL-U11 | 合法范围模式 | min=3000, max=8000 | 校验通过 | 通过 | PASS |
| SAL-U12 | 非法运算符枚举拒绝 | operator="like" | ValidationError | 拒绝 | PASS |
| SAL-U13 | 更新负数金额拒绝 | `SalaryUpdate(bonus=-1)` | ValidationError | 拒绝 | PASS |
| SAL-U14 | employee 创建被拒且不落库 | employee 调 `create_salary` | FORBIDDEN，mock 未被调用 | 一致 | PASS |
| SAL-U15 | boss/finance 创建注入 operator_id 并审计 | 参数化两角色调 `create_salary` | 注入 operator_id、审计 after_data.total="9500.00" | 一致 | PASS |
| SAL-U16 | 重复月份创建被拒 | 同员工同月份已存在时再次创建 | PARAM_INVALID，不调用 create | 一致 | PASS |
| SAL-U17 | employee 更新被拒 | employee 调 `update_salary` | FORBIDDEN | 一致 | PASS |
| SAL-U18 | 更新目标不存在 | finance 更新 id=999 | RESOURCE_NOT_FOUND | 一致 | PASS |
| SAL-U19 | 更新审计 before/after | finance 更新 bonus 1000→1500 | 审计 before="1000.00" after="1500.00" | 一致 | PASS |
| SAL-U20 | 查询结果序列化与分页结构 | mock `search_with_range` 返回 2 行 | Decimal→str、datetime→iso、total=2 | 一致 | PASS |
| SAL-U21 | 空结果 | mock 返回 ([], 0) | items=[]、total=0 | 一致 | PASS |

### 5.2 API 集成测试（SAL-01 ~ SAL-17，17 条全通过）

| 用例 ID | 验证点 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|--------|----------|----------|----------|:----:|
| SAL-01 | 权限矩阵：employee 创建被拒 | employee POST /salaries | 403 | HTTP 403 | PASS |
| SAL-02 | 权限矩阵：finance 创建成功 | finance POST /salaries（唯一月份） | 200 且返回 id | HTTP 200 id=14 | PASS |
| SAL-17 | 异常：重复月份创建返回友好错误 | 同员工同月份再次 POST | 400（修复前为 500） | HTTP 400 | PASS |
| SAL-03 | 边界：月份格式非法 | "2099-8" | 422 | HTTP 422 | PASS |
| SAL-04 | 边界：负数金额 | base_pay=-100 | 422 | HTTP 422 | PASS |
| SAL-05 | 行级权限：employee 仅见本人 | employee GET /salaries | 包含本人记录 | 已包含 | PASS |
| SAL-06 | 行级权限：finance 见全公司 | finance GET /salaries | 包含目标员工记录 | 已包含 | PASS |
| SAL-07 | 边界：单值模式不完整 | field+operator 无 value | 422 | HTTP 422 | PASS |
| SAL-08 | 边界：min>max | min=9000, max=1000 | 422 | HTTP 422 | PASS |
| SAL-09 | 条件过滤：total>7000 命中 | 单值查询 gt 7000 | 包含创建记录 | total=9 命中 | PASS |
| SAL-10 | 条件过滤：5000~8000 命中 | 范围查询 | 包含创建记录 | 已命中 | PASS |
| SAL-11 | 排序：total 降序 | order_field=total&order_dir=desc | 非递增序列 | 排序正确 | PASS |
| SAL-12 | 权限矩阵：employee 更新被拒 | employee PUT /salaries/{id} | 403 | HTTP 403 | PASS |
| SAL-13 | 权限矩阵：finance 更新成功 | finance PUT bonus=800 | 200 | HTTP 200 | PASS |
| SAL-14 | 数据流转：员工查询到更新后总额 | 更新后 employee GET | total="7800.00" | 7800.00 | PASS |
| SAL-15 | 异常：更新不存在返回 404 | PUT /salaries/9999999 | 404 | HTTP 404 | PASS |
| SAL-16 | 数据流转：审计日志含工资操作 | boss GET /audit/logs | 含 "salaries:{id}" | 已包含 | PASS |

### 5.3 UI 交互测试（见第七节 C 组用例）

---

## 六、C4 AI 服务切换模块测试

### 6.1 单元测试（`tests/test_ai_service.py`，15 条全通过）

| 用例 ID | 用例名称 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|----------|----------|----------|----------|:----:|
| AI-U1 | 活跃提供商以 DB 为准 | mock config=「dify」 | 返回 DIFY | 一致 | PASS |
| AI-U2 | DB 配置非法值回退 auto | mock config=「hacked」 | 返回 AUTO（不崩溃） | 一致 | PASS |
| AI-U3 | 无 DB 场景从 Redis 缓存读取 | fake_redis 预置 cloud | 返回 CLOUD | 一致 | PASS |
| AI-U4 | 缓存为空回退 auto | fake_redis 无缓存 | 返回 AUTO | 一致 | PASS |
| AI-U5 | cloud 可用性=熔断器未打开 | 熔断器开/关 | False/True | 一致 | PASS |
| AI-U6 | dify 探测异常兜底 false | rag_service 抛 TimeoutError | False | 一致 | PASS |
| AI-U7 | auto 恒可用 | 直接调用 | True | 一致 | PASS |
| AI-U8 | 同目标切换 noop | 当前 cloud 再切 cloud | switched=False、不写日志 | 一致 | PASS |
| AI-U9 | 目标不可用拒绝并记录 failed | 探测 False 切 cloud | 拒绝、历史 status=failed | 一致 | PASS |
| AI-U10 | 切换成功更新配置+缓存+审计 | auto→cloud 全链路 | switched=True、Redis="cloud"、success 日志、审计 before/after | 一致 | PASS |
| AI-U11 | 缓存同步失败回滚 DB | `_set_cache` 抛异常 | 配置回滚 auto、status=rolled_back | 一致 | PASS |
| AI-U12 | 非法提供商 ValueError | 切「local」 | 抛 ValueError | 一致 | PASS |
| AI-U13 | 切换后再次读取返回新值 | 切 cloud 后读状态 | before=AUTO、after=CLOUD | 一致 | PASS |
| AI-U14 | 历史分页与 operator_id 过滤 | page=2 查过滤 | skip=20、limit=20、operator_id 透传 | 一致 | PASS |
| AI-U15 | 第 2 页 offset 计算 | page=2, page_size=20 | skip=20 | 一致 | PASS |

### 6.2 API 集成测试（AI-01 ~ AI-07，7 条全通过）

| 用例 ID | 验证点 | 测试步骤 | 预期结果 | 实际结果 | 判定 |
|---------|--------|----------|----------|----------|:----:|
| AI-01 | 状态接口返回 3 个提供商 | employee GET /ai-service/status | 200，含 auto/cloud/dify | 与预期一致 | PASS |
| AI-02 | 权限放宽：employee 可切换 | employee POST switch=cloud | 200，switched=true，msg「已切换到『云端 AI』」 | 一致 | PASS |
| AI-03 | 数据流转：切换后状态一致 | 切换后 GET /status | active_provider=cloud | 一致 | PASS |
| AI-04 | 同目标不重复切换 | 再次 POST switch=cloud | switched=false | 一致 | PASS |
| AI-05 | 异常：非法提供商 | POST switch=local | 422 | HTTP 422 | PASS |
| AI-06 | 历史按 operator_id 过滤 | GET /switches?operator_id=3 | total≥1 且最新 to_provider=cloud | 一致 | PASS |
| AI-07 | 恢复：切回 auto 状态一致 | POST switch=auto 后 GET /status | active_provider=auto | 一致 | PASS |

### 6.3 UI 交互测试（见第七节 D 组用例）

---

## 七、UI 交互测试（真实浏览器自动化，25 条全通过）

### A 组：登录与角色界面验证（employee）

| 用例 | 操作 | 预期结果 | 实际结果 | 判定 |
|------|------|----------|----------|:----:|
| UI-A1 | employee/123456 登录 | 登录成功跳转 /chat | 成功进入 AI 对话页 | PASS |
| UI-A2 | 检查登录后页面 | 进入对话页 | URL=/chat，标题「AI 对话」 | PASS |
| UI-A3 | 检查左侧菜单 | 仅 3 项（对话/工资/公告），无管理菜单 | 3 项，无用户/角色/审计/AI 服务管理 | PASS |
| UI-A4 | 员工进入公告中心 | 无「发布公告」按钮，仅显示已发布 | 无发布按钮，列表仅「已发布」 | PASS |
| UI-A5 | 员工进入工资查询 | 无新增/编辑按钮，姓名仅本人 | 无按钮，仅本人（张三） | PASS |
| UI-A6 | 退出登录 | 返回登录页 | 跳转 /login | PASS |

### B 组：公告模块管理操作（finance）

| 用例 | 操作 | 预期结果 | 实际结果 | 判定 |
|------|------|----------|----------|:----:|
| UI-B7 | finance 登录 | 登录成功 | 成功 | PASS |
| UI-B8 | 进入公告中心 | 显示「发布公告」按钮 | 按钮存在（员工视角无） | PASS |
| UI-B9 | 发布公告（标题+内容+全员可见） | 提示发布成功且列表出现 | 提示「公告发布成功」，列表出现 | PASS |
| UI-B10 | 下架刚发布公告 | 提示下架成功，状态变「已下架」 | 提示「公告已下架」，状态列已下架 | PASS |
| UI-B11 | 退出登录 | 返回登录页 | 成功退出 | PASS |

### C 组：工资模块管理操作（finance）

| 用例 | 操作 | 预期结果 | 实际结果 | 判定 |
|------|------|----------|----------|:----:|
| UI-C12 | finance 登录 | 登录成功 | 成功 | PASS |
| UI-C13 | 进入工资查询 | 显示「新增工资」按钮 | 按钮存在 | PASS |
| UI-C14 | 新增工资（张三/月份/8888） | 提示创建成功且表格出现 | 提示成功，记录 8888.00 | PASS |
| UI-C15 | 编辑该记录奖金改 100 | 提示更新成功，奖金 100.00 | 提示成功，应发 8988.00 | PASS |
| UI-C16 | 精确比较查询（应发>8000） | 结果包含该记录 | 命中 8988.00 共 8 条 | PASS |
| UI-C17 | 退出登录 | 返回登录页 | 成功退出 | PASS |

### D 组：AI 服务管理（boss）

| 用例 | 操作 | 预期结果 | 实际结果 | 判定 |
|------|------|----------|----------|:----:|
| UI-D18 | boss 登录 | 登录成功 | 成功，右上角「杨总 总裁」 | PASS |
| UI-D19 | 菜单含「AI 服务管理」并进入 | 页面标题「AI 服务管理」 | URL=/ai-service | PASS |
| UI-D20 | 页面结构：活跃横幅+3 卡片+历史表 | 横幅、3 张卡片、历史表格存在 | 智能路由/云端 AI/Dify 平台 三卡片 | PASS |
| UI-D21 | 点击「云端 AI」切换 | 横幅更新、卡片活跃、历史新增成功行 | 横幅「云端 AI」活跃，历史：杨总 智能路由→云端 AI 成功 | PASS |
| UI-D22 | 再点已活跃卡片 | 不重复切换 | 无新增历史行 | PASS |
| UI-D23 | 切回「智能路由」 | 恢复活跃 | 横幅恢复智能路由，历史新增成功行 | PASS |
| UI-D24 | 环境恢复验证 | GET /ai-service/status | active_provider=auto | PASS |

### E 组：权限路由（employee 访问受限页面）

| 用例 | 操作 | 预期结果 | 实际结果 | 判定 |
|------|------|----------|----------|:----:|
| UI-E25 | employee 直接访问 /ai-service 与 /users | 前端路由守卫拦截 | 均渲染 403 无权限页，无业务 API 请求 | PASS |

---

## 八、发现的缺陷清单

| 编号 | 严重度 | 模块 | 缺陷描述 | 处置 |
|------|:------:|------|----------|------|
| DEF-01 | 高 | C3 工资 | 重复创建同员工同月份工资时，唯一键冲突未捕获，返回 500 内部错误（`Duplicate entry ... uk_user_month`），应返回友好 4xx | **已修复**：`create_salary` 前置查询 `get_by_user_month`，已存在时抛 `BizException(PARAM_INVALID)` 返回 400；新增单元用例 SAL-U16 与集成用例 SAL-17 回归验证 |
| DEF-02 | 中 | C4 AI | AI 服务管理页横幅把 cloud 提供商显示为「云端直连」，与卡片/切换历史/后端接口名称「云端 AI」不一致 | **已修复**：横幅 `statusTag` 映射 label 改为「云端 AI」；浏览器验证横幅/卡片/历史三处一致 |
| DEF-03 | 中 | C4 AI | 横幅「最后切换」时间由 MySQL `CURRENT_TIMESTAMP`(UTC) 生成，与切换历史 `now_cn()`（东八区）相差 8 小时 | **已修复**：`switch_provider` 显式写入 `cfg.update_time = now_cn()`，时间来源统一；浏览器验证横幅与历史时间完全一致 |
| DEF-04 | 信息 | C4 AI | `/ai-service/*` 接口允许任意登录用户调用（employee 可切换） | **设计确认项**：C4 需求明确"对话过程中手动切换"需权限放宽，路由注释与 e2e 用例 AI-02 均以此为准；管理页面仍限定 boss 可见。不作为缺陷 |

**修复效果验证**：
- DEF-01：`POST /api/v1/salaries`（重复月份）由 500 变为 400，SAL-17 PASS；
- DEF-02：横幅显示「云端 AI」，与卡片、历史一致，UI-D21 PASS；
- DEF-03：横幅「最后切换」与历史表格时间相同（10:19:38 = 10:19:38），无 8 小时偏差。

---

## 九、模块间数据流转一致性验证

| 流转链路 | 验证方式 | 结果 |
|----------|----------|:----:|
| 公告创建 → 员工/管理角色可见性差异 | ANN-02/07/08/11/12 + UI-B9/B10 | PASS |
| 公告下架 → 员工列表实时隐藏、boss 仍可见 | ANN-04/11/12 | PASS |
| 工资创建 → 员工仅见本人 / finance 见全公司 | SAL-05/06 | PASS |
| 工资更新 → 员工查询到新总额 | SAL-13/14 | PASS |
| 工资操作 → 审计日志可追溯 | SAL-16 | PASS |
| AI 切换 → 状态实时一致（DB+Redis+前端横幅） | AI-02/03/07 + UI-D21/D23 | PASS |
| AI 切换 → 历史按操作人过滤 | AI-06 | PASS |
| AI 切换 → 审计日志记录 before/after | AI-U10 | PASS |

## 十、测试结论

- 单元测试 82/82 通过、API 集成测试 36/36 通过、UI 交互测试 25/25 通过，**整体通过率 100%**；
- C2 公告、C3 工资、C4 AI 服务切换模块的核心功能、权限矩阵、边界条件、异常场景、UI 交互及跨模块数据流转均已验证；
- 测试期间发现并修复 3 项真实缺陷（DEF-01~03），均已回归验证；
- 测试残留数据（UI 测试发布的公告「UI测试公告-1786413765」（已下架）、工资记录（张三/2026-07）与 AI 切换历史）保留在系统，不影响功能。
