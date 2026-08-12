# C5 前端测试基建 + D2/D3 文档补全交付

## 一、概述

| 项目 | 内容 |
|------|------|
| 任务 | C5：构建前端测试基础设施（环境配置 / 框架搭建 / 自动化脚本 / 报告生成）；D2：补全 04/06/09 号缺口文档；D3：同步部署手册至当前实现 |
| 完成时间 | 2026-08-11 |
| 涉及文件 | 前端测试基建（`frontend/package.json`、`frontend/vitest.config.ts`、`frontend/tests/**`）；文档（`docs/04-security-design.md`、`docs/06-test-strategy.md`、`docs/09-ci-cd.md`、`docs/07-deployment.md`、`frontend/README.md`） |
| 验证环境 | Windows 主机 + Docker（node:18-alpine 容器运行前端测试与生产构建） |

## 二、C5 前端测试基建

### 2.1 基础设施

| 组件 | 选型与配置 |
|------|-----------|
| 测试运行器 | vitest ^3（jsdom 环境，`globals: true`） |
| 组件挂载 | @vue/test-utils ^2.4 |
| DOM 模拟 | jsdom ^25 |
| 覆盖率 | @vitest/coverage-v8（text / html / lcov，输出 `frontend/coverage/`） |
| CI 报告 | JUnit XML（`npm run test:report` → `frontend/test-results/junit.xml`） |
| 环境 polyfill | `tests/setup.ts`：ResizeObserver / IntersectionObserver / matchMedia / `ElMessage` / `ElMessageBox` mock |
| Element Plus 适配 | `server.deps.inline: ['element-plus', '@element-plus/icons-vue']`，避免 ESM CSS 在 Node 原生解析时报 `Unknown file extension ".css"` |

### 2.2 测试脚本（`frontend/package.json`）

```bash
npm test              # 单次运行全部测试（CI 推荐）
npm run test:watch    # 监听模式
npm run test:coverage # 覆盖率报告（text + html + lcov）
npm run test:report   # 生成 JUnit XML（test-results/junit.xml）
```

### 2.3 用例分布（10 个文件 / 71 用例）

| 文件 | 覆盖范围 |
|------|----------|
| utils/validate.test.ts（13） | 用户名/密码/手机号/月份校验 |
| utils/format.test.ts（14） | 时间/金额/脱敏/截断格式化 |
| utils/storage.test.ts（6） | localStorage 封装读写与容错 |
| composables/useDebounce.test.ts（4） | 防抖时序与 pending 状态 |
| stores/user.store.test.ts（7） | 登录态、权限判断、登出、持久化恢复 |
| stores/aiService.store.test.ts（4） | 状态加载、切换事务、并发保护 |
| components/ChatInput.test.ts（6） | 输入联动、发送防抖、Enter/Shift+Enter |
| components/ModelSelector.test.ts（4） | AI 切换器展示与最近使用加载 |
| views/AnnouncementListView.test.ts（8） | 公告列表、状态标签、角色权限（发布/下架） |
| views/SalaryListView.test.ts（5） | 工资列表、金额格式化、角色权限、失败兜底 |

覆盖了任务要求的四大核心场景：**聊天（ChatInput / ModelSelector）、公告、工资、AI 服务切换器**。

### 2.4 验证结果

```
Test Files  10 passed (10)
Tests       71 passed (71)
覆盖率报告：text + html + lcov 已生成（coverage/）
JUnit 报告：tests="71" failures="0" errors="0"（test-results/junit.xml）
生产构建：vue-tsc --noEmit + vite build 通过（无类型错误）
```

无 Node 环境时的运行方式：

```bash
docker run --rm -v <frontend目录>:/app -w /app node:18-alpine \
  sh -c "npm install --registry=https://registry.npmmirror.com && npm test"
```

## 三、D2 缺口文档补全

新增 3 个编号缺口文档，并与既有文档建立交叉引用（03↔04↔06↔07↔09）：

| 文档 | 内容要点 |
|------|----------|
| [04-security-design.md](04-security-design.md) | 安全总览图、JWT+bcrypt 认证、Token 黑名单、RBAC 角色矩阵与行级数据权限、分级限流（Redis 原子 Lua 脚本）、SQL 注入防护、熔断降级、数据安全（utf8mb4 / 密码哈希）、审计追踪（operation_log / switch_log、`now_cn()` 时区约定）、安全编码约定 |
| [06-test-strategy.md](06-test-strategy.md) | 测试分层 L1（后端 pytest 97 用例）/ L2（前端 vitest 71 用例）/ L3（e2e 36 断言）体系图、用例分布表、Docker 执行方式、质量门禁建议（前端 ≥ 60% 覆盖率目标、后端维持基线） |
| [09-ci-cd.md](09-ci-cd.md) | 六阶段流水线设计（静态检查→单元→集成→构建→部署→冒烟）、GitHub Actions 示例（backend-test / frontend-test / deploy 三个 job，含 JUnit 产物上传）、部署注意事项（alembic 迁移 / 无源码挂载重建 / monitor profile / Dify 独立部署 / 凭据管理）、回滚策略 |

## 四、D3 部署手册同步

[07-deployment.md](07-deployment.md) 按当前实现全面重写，修复与既有文档不一致之处：

- **Dify 独立部署**：明确占用宿主 80（`D:\dify\docker` 独立编排），前端 Nginx 映射 8080，`DIFY_BASE_URL=http://host.docker.internal/v1`；
- **服务清单**：8 服务（mysql / redis / chromadb / backend / worker / frontend / prometheus / grafana），标注 monitor profile 可选启动；
- **构建要点**：容器无源码挂载，代码变更须 `docker-compose build` 后 `up -d`；
- **Nginx 缓存策略**：HTML 不缓存、带 hash 的 JS/CSS `immutable` 长缓存、`/api/` 反代关闭 `proxy_buffering`（SSE 支持）；
- **数据库迁移**：alembic 临时容器命令 + seed 脚本幂等说明；
- **监控链路**：`up{job="backend"}==1` 验证、告警规则表；
- **模块运维要点**：公告权限语义、工资防重 400、worker healthcheck 禁用说明；
- **资源建议** 与回滚策略。

## 五、补充修改

| 文件 | 变更 |
|------|------|
| `frontend/README.md` | 目录结构补充 vitest 配置与 tests/；新增「单元测试（Vitest）」章节（命令与 Docker 运行方式）；修正「快速启动」标题 |
| `.gitignore` | 新增 `frontend/coverage/`、`frontend/test-results/` |
| `deploy/docker-compose.yml` | 移除过时 `version` 属性（仅保留部署参考说明） |
| `project/README.md`（随任务清单一并更新） | 文档索引补充 04/06/09/19，开发阶段第 6 项与测试说明同步 |

## 六、质量门禁核对

1. ✅ 前端 `npm test`：71/71 通过；
2. ✅ `vue-tsc --noEmit` + `npm run build`：生产构建通过（无类型错误）；
3. ✅ 覆盖率报告（v8）与 JUnit XML 报告可生成；
4. ✅ 文档交叉引用：03↔04↔06↔07↔09↔19 互引闭环，路径均为相对引用；
5. ✅ `docker-compose config` 校验通过（version 警告已消除，见 [18-b3b4-compose-seed-fix.md](18-b3b4-compose-seed-fix.md)）。

## 七、相关文档

- [06 - 测试方案](06-test-strategy.md)：测试分层总纲（C5 基建已并入）
- [07 - 部署手册](07-deployment.md) / [04 - 安全设计](04-security-design.md) / [09 - CI/CD](09-ci-cd.md)：本轮交付内容
- [15 - C2/C3/C4 测试报告](15-c2c3c4-test-report.md)：既有测试体系基线
