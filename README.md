[README.md](https://github.com/user-attachments/files/31256488/README.md)
# 公司权限管理系统

基于 **RAG 技术与 DeepSeek** 的企业级权限管理系统，融合双模型路由（云端大模型 + Dify RAG 知识库），并支持在**云端 AI 服务与 Dify 平台之间一键灵活切换**。系统内置**可视化角色权限管理**（权限变更实时生效）、**数据行级权限控制**与**审计 / 日志双通道留痕**，实现安全可控的智能化公司管理。

## 核心特性

- **AI 双引擎**：云端 DeepSeek-V3 直连 + Dify 工作流（知识库检索与生成一站式）
- **提供商灵活切换**：`auto`（智能路由）/ `cloud`（云端 AI）/ `dify`（Dify 平台）三模式一键切换，切换具备事务性（失败自动回滚）；对话页内嵌切换器支持对话中实时切换、最近使用快速回切，不中断当前对话上下文
- **对话历史管理**：用户级对话会话隔离（换账号不串话），历史记录持久化，支持最近 24 小时查询、分页与时间筛选
- **完整安全体系**：JWT 认证、RBAC 角色权限（可视化角色管理 + 权限配置**实时生效，无需重新登录**）、数据行级权限过滤、Prompt 注入检测、分级限流与熔断
- **对话增强**：SSE 流式输出、多轮记忆 + Celery 异步摘要、查询缓存、结构化查询结果
- **公告中心**：公告发布 / 下架 / 重新发布，支持部门定向可见性与角色权限控制
- **工资管理**：录入 / 修改 / 按月批量核算 / 删除（二次确认），条件组合筛选、排序、导出，数据行级权限（employee 仅本人，boss/finance 全公司）
- **审计留痕**：业务操作审计（含变更前后快照与失败原因）与权限检查日志覆盖全流程，支持多维筛选与 CSV / Excel 导出
- **运行日志**：系统运行日志按级别 / 模块 / 时间 / 用户筛选，异步落库、敏感信息脱敏、请求标识贯穿链路，关键操作、错误与性能指标全程可追溯

## 功能模块总览

| 模块 | 页面 / 路由 | 入口权限 | 主要功能 |
|------|-------------|:--------:|----------|
| AI 对话 | `/chat` | 所有登录用户 | SSE 流式对话、多轮记忆、异步摘要、查询缓存、结构化查询结果、对话中切换 AI 服务、**历史记录查询（24h 窗口 + 分页）** |
| 工资查询 | `/salary` | 所有登录用户 | 按月份 / 部门 / 金额字段组合筛选（精确比较或区间范围）、排序、Excel 导出、常用条件保存；boss/finance 可录入 / 编辑 / **按月核算** / 删除（二次确认） |
| 公告中心 | `/announcement` | 所有登录用户 | 公告查看与详情；finance/boss 可发布、下架、重新发布，支持部门定向可见 |
| 用户管理 | `/users` | boss | 用户新增 / 编辑 / 删除（二次确认）、角色分配 |
| 角色权限 | `/roles` | boss | 角色**创建 / 修改 / 删除**（内置角色保护、删除二次确认）、按模块分组勾选权限并全量保存，**变更实时生效无需重新登录** |
| 审计日志 | `/audit` | boss | 业务操作审计 + 权限检查日志，含操作人 / 目标 / 结果 / 失败原因 / IP / 时间，支持多维筛选与 **CSV / Excel 导出** |
| 系统日志 | `/logs` | boss | 系统运行日志（DEBUG ~ CRITICAL），按级别 / 模块 / 时间 / 用户筛选，含请求标识与异常堆栈 |
| AI 服务管理 | `/ai-service` | boss | 全局提供商状态与实时可用性、一键切换、切换历史查询 |

## 技术栈

| 层级 | 选型 |
|------|------|
| 前端 | Vue3 + Vite + TypeScript + Element Plus + Pinia + Vue Router 4 |
| 后端 | Python FastAPI（异步）+ SQLAlchemy 2.0 + Alembic |
| 数据库 | MySQL 8.0（业务数据）+ ChromaDB（向量库）+ Redis 7（缓存） |
| AI 能力 | DeepSeek-V3（云端）+ Dify RAG 工作流 |
| 部署 | Docker Compose + Nginx + Prometheus + Grafana |

## 目录结构

```
project/
├── backend/        # FastAPI 后端（Router/Service/DAO/Model 四层架构）
├── frontend/       # Vue3 前端
├── rag_kb/         # RAG 知识库与 Dify 工作流（文档/脚本/DSL）
├── deploy/         # 部署运维配置（Docker/Nginx/MySQL/Redis/Prometheus）
├── docs/           # 项目文档
└── scripts/        # 辅助脚本（Windows 初始化/启动）
```

## 快速启动

### 环境要求

- Docker 24+ & Docker Compose v2（推荐方式）
- 或本地环境：Python 3.11+、Node.js 18+、MySQL 8.0、Redis 7

### 方式一：Docker 一键启动（推荐）

```bash
# 1. 复制环境变量配置并填入实际的密码与 API Key
cp .env.example .env
# 2. 启动全部服务（MySQL/Redis/ChromaDB/Backend/Frontend）
docker-compose up -d
# 3. 查看服务状态
docker-compose ps
```

可选组件（按需追加）：

```bash
# 含监控（Prometheus/Grafana）
docker-compose --profile monitor up -d
```

> 注意：Dify 为独立部署的服务（经宿主 80 端口 nginx 反代），不包含在本项目 Compose 中。
> 当宿主 80 被 Dify nginx 占用时，公司前端映射到 **8080** 端口；若 80 空闲，可将
> `docker-compose.yml` 中 frontend 的 `"8080:80"` 改回 `"80:80"`。

### 方式二：本地开发模式

```powershell
# 检查环境依赖
.\scripts\check-env.ps1

# 一键初始化（创建虚拟环境、安装依赖）
.\scripts\windows\init-project.ps1

# 分别启动后端与前端
.\scripts\windows\start-backend.ps1
.\scripts\windows\start-frontend.ps1
```

### 服务访问地址

| 服务 | 地址 | 说明 |
|------|------|------|
| 公司前端 | http://localhost:8080 | 管理系统界面 |
| 后端 API 文档 | http://localhost:8000/docs | Swagger UI |
| Dify 控制台 | http://localhost | Dify 平台（宿主 80 nginx 反代） |
| Dify Service API | http://localhost/v1 | 业务后端经 `host.docker.internal/v1` 访问 |
| MySQL | localhost:3306 | 业务数据库 |
| Redis | localhost:6379 | 缓存与记忆 |
| ChromaDB | localhost:8001 | 向量库 |
| Prometheus | http://localhost:9090 | 指标采集（monitor profile） |
| Grafana | http://localhost:3030 | 可视化大盘（monitor profile） |

## AI 服务提供商切换

系统提供三个全局提供商模式，可在 **AI 服务管理** 页面（Boss 权限）或**对话页切换器**中一键切换：

| 模式 | 行为 |
|------|------|
| `auto` 智能路由 | 按问题关键词自动分流云端模型与 Dify 知识库 |
| `cloud` 云端 AI | 全部对话走 DeepSeek-V3 大模型 |
| `dify` Dify 平台 | 全部对话走 Dify 工作流（知识库检索 + 生成） |

### 对话页内嵌切换器

聊天页面工具栏内置提供商切换下拉（所有登录用户可用），支持在对话过程中**实时切换**且不中断当前对话上下文：

- **实时可用性展示**：下拉项标记各提供商的实时探测状态（服务正常 / 不可用），不可用时切换自动禁用；
- **最近使用快速回切**：根据当前用户的历史成功切换记录，展示最近 3 个服务供一键回切；
- **管理入口**：Boss 用户可直接从下拉跳转 AI 服务管理页。

### 关键机制

- **状态管理**：活跃提供商持久化到 `ai_service_configs` 单行表，Redis 缓存快速读取，聊天页工具栏实时展示当前提供商
- **事务性切换**：探测目标可用性 → 更新数据库 → 同步 Redis 缓存，任一步失败自动回滚并记录 `rolled_back` 状态
- **切换历史**：每次操作写入 `ai_service_switch_logs`，可在管理页查看操作人、切换前后状态、结果与时间（支持按操作人过滤）
- **审计日志**：切换操作同时写入 `operation_logs` 与系统日志，包含操作人、时间戳与切换前后状态

## 公告中心

公告模块用于向员工发布公司通知，支持发布、下架与重新发布的完整生命周期管理：

- **发布**：填写标题、正文并选择可见范围（全体员工 / 管理层 / 财务部 / 技术部等），支持直接发布或保存为草稿；
- **状态管理**：已发布公告可下架（员工端即时隐藏），下架公告可重新发布；
- **可见性规则**：普通员工仅能看到**已发布且部门范围命中**的公告；finance / boss 管理角色可查看全部公告（含草稿与下架）；
- **权限控制**：发布需 `announcement:create`、状态变更需 `announcement:update`（finance / boss 默认具备）；
- **数据模型**：`announcements` 表（标题、正文、发布人、发布时间、状态、可见部门），按状态与发布人建立索引。

## 工资管理

工资模块用于员工薪资的录入、查询与分析：

- **查询与筛选**：支持按员工（行级权限自动过滤）、月份、部门及金额字段（基本工资 / 应发工资）进行**精确比较**（大于 / 小于 / 等于 / 大于等于 / 小于等于）或**区间范围**（min / max）组合过滤，可多字段排序、分页查看，并**导出 Excel**；常用查询条件自动记忆；
- **录入与修改**：boss / finance 具备录入（`salary:create`）与修改（`salary:update`）权限，员工不可操作；同一员工同一月份仅允许一条记录，重复创建返回 400 友好提示；
- **核算与删除**：支持按月份**批量核算**（`salary:settle`，核算后锁定防重复）；记录可删除（二次确认、逻辑删除，仅 boss / finance）；
- **行级数据权限**：employee 仅能查看本人工资，boss / finance 可查看全公司；
- **审计留痕**：创建与修改均记录操作审计，含修改前后完整工资明细（before / after）；
- **数据模型**：`salaries` 表（员工、月份、基本工资、奖金、扣款、应发工资、操作人），`(user_id, salary_month)` 联合唯一约束，按操作人建立索引。

## 角色权限管理

角色模块用于维护系统角色及功能访问权限，是 RBAC 权限体系的运营入口（仅 boss 可操作）：

- **角色生命周期**：创建（角色编码 + 名称 + 描述）、修改、删除；内置角色（boss / finance / employee）受保护不可删除，删除前二次确认；删除有用户引用的角色会被拒绝并提示；
- **数据校验**：角色编码强制 `^[a-z][a-z0-9_]{1,31}$` 格式；角色编码 / 名称均防重复创建；分配权限时校验权限项合法性；
- **权限配置**：按功能模块（用户 / 工资 / 公告 / AI 对话 / 审计等）分组勾选，支持模块全选 / 清空与实时预览计数，保存时全量覆盖原配置，并明确提示"权限变更将影响该角色下所有用户"；
- **实时生效**：权限数据落库后立即失效 Redis 权限缓存（`role:auth:{role_id}`），已登录用户**下一次请求即按新权限校验，无需重新登录**；前端路由守卫节流静默刷新本地权限快照；
- **数据模型**：`roles`（角色）、`permissions`（权限点：权限码 + 路由 + 方法）、`role_permissions`（关联，唯一约束）三表，权限校验实时查询关联数据。

## 审计与日志

系统提供**业务审计**与**运行日志**双通道，覆盖"谁在什么时间做了什么、结果如何"的全链路留痕：

- **业务审计（operation_logs）**：AuditMiddleware 自动记录全部写操作（POST / PUT / DELETE），成功与失败均记录；每条含操作人（ID + 姓名冗余）、模块、操作类型、结果、失败原因、IP、变更摘要与前后快照；支持按类型 / 模块 / 时间范围筛选，一键导出 CSV（utf-8-sig）或 Excel；
- **运行日志（system_logs）**：Loguru 结构化落库（WARNING 及以上异步写库），记录请求标识、用户标识、模块、函数、行号与异常堆栈，支持按级别 / 模块 / 时间 / 用户组合筛选，敏感信息自动脱敏；
- **权限检查日志**：RBAC 中间件拒绝 403 时独立记录拒绝原因，与业务操作审计互补，便于越权行为追溯。

## AI 对话历史

- **用户级隔离**：对话历史按 `user_id` 强隔离，DAO 层强制过滤，切换账号互不可见、互不串话；
- **持久化与查询**：每次对话独立事务落库（失败不阻塞主流程），支持最近 24 小时窗口、分页与时间筛选，走独立限流分组不挤占对话配额。

## 环境变量配置

`.env` 关键配置项（完整模板见 [.env.example](./.env.example)）：

| 变量 | 说明 |
|------|------|
| `MYSQL_*` / `REDIS_PASSWORD` | 数据库与缓存凭据 |
| `JWT_SECRET_KEY` | JWT 签名密钥（生产环境使用强随机串） |
| `DEEPSEEK_API_KEY` | DeepSeek-V3 云端模型密钥 |
| `DIFY_BASE_URL` | Dify Service API 地址，本机部署为 `http://host.docker.internal/v1`（经宿主 80 反代），同网络可配 `http://dify:3000/v1` |
| `DIFY_API_KEY` | Dify 应用 API Key（`app-` 前缀） |
| `CHROMA_*` | ChromaDB 地址与知识库集合 |
| `CORS_ORIGINS` | 允许的前端来源，需包含实际访问地址（如 `http://localhost:8080`） |

## 测试账号

| 角色 | 用户名 | 密码 | 权限范围 |
|------|--------|------|----------|
| Boss | boss | 123456 | 全公司数据、用户 / 角色权限 / 审计 / 日志 / AI 服务管理 |
| Finance | finance | 123456 | 全公司工资数据、公告管理 |
| Employee | employee | 123456 | 仅个人数据 |

## 开发阶段

对应实施文档的 7 个阶段：

1. ✅ 基础架构与数据库设计
2. ✅ DeepSeek 云端模型集成
3. ✅ RAG 知识库搭建（Dify 工作流 + 知识文档入库，见 `rag_kb/`）
4. ✅ 后端核心接口与记忆功能（对话/记忆/摘要/限流/审计）
5. ✅ 前端页面与路由交互（含 AI 服务管理页）
6. ✅ 最终验收与稳定化：分级限流优化（B1）、Celery 异步摘要部署（A1）、角色权限管理页（A2）、Alembic 迁移基线补全（B2）、公告 / 工资模块修复（C2/C3）、AI 服务切换完整测试（C4）、后端测试补全（C1）、Dify 服务恢复与故障排查、监控 Profile 验证与 Compose 骨架清理（A3/A4）、Compose 警告清理与 Seed 脚本修复（B3/B4）、前端测试基建与文档补全（C5/D2/D3）、端到端脚本整合与数据清理（E1/E2）；以上工作项均已完成并通过全量回归验证，详见 [docs/11](docs/11-rate-limit-fix.md)~[docs/20](docs/20-e1e2-delivery.md)

> 当前已交付功能均经三层测试验证：后端 pytest 单元测试 **174 用例**、前端 vitest 单元测试 **115 用例**、API 集成测试脚本（认证 / 公告 / 工资 / AI 服务 / 角色权限 / 实时权限生效）全量通过，通过率 100%（详见 [docs/06-test-strategy.md](docs/06-test-strategy.md)、[docs/13-tests-completion.md](docs/13-tests-completion.md)、[docs/15-c2c3c4-test-report.md](docs/15-c2c3c4-test-report.md)、[docs/19-c5-d2-d3-delivery.md](docs/19-c5-d2-d3-delivery.md) 与 [docs/20-e1e2-delivery.md](docs/20-e1e2-delivery.md)）。

## 文档索引

- [架构设计](docs/01-architecture.md)
- [数据库设计](docs/02-database-design.md)
- [API 接口规范](docs/03-api-specification.md)
- [安全设计](docs/04-security-design.md)
- [RAG 工作流](docs/05-rag-workflow.md)
- [测试方案](docs/06-test-strategy.md)
- [部署手册](docs/07-deployment.md)
- [开发指南](docs/08-development.md)
- [CI/CD 方案](docs/09-ci-cd.md)
- [Dify 故障排查与修复](docs/10-dify-troubleshooting.md)
- [限流策略分级优化记录](docs/11-rate-limit-fix.md)
- [Celery 后台任务部署记录](docs/12-celery-worker-fix.md)
- [后端测试补全记录](docs/13-tests-completion.md)
- [角色权限管理页面实现](docs/14-role-permission-page.md)
- [C2/C3/C4 模块测试报告](docs/15-c2c3c4-test-report.md)
- [Alembic 迁移基线补全](docs/16-alembic-baseline.md)
- [监控 Profile 验证与 Compose 骨架清理](docs/17-a3a4-monitoring-cleanup.md)
- [Compose 警告清理与 Seed 脚本修复](docs/18-b3b4-compose-seed-fix.md)
- [C5 前端测试基建与 D2/D3 文档补全](docs/19-c5-d2-d3-delivery.md)
- [E1/E2 端到端脚本整合与数据清理](docs/20-e1e2-delivery.md)
- [多 Agent 系统技术文档](docs/21-multi-agent-system.md)
- [RAG 知识库模块](rag_kb/README.md)
- [部署运维配置](deploy/README.md)

## License

Internal use only.
