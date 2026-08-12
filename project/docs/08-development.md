# 08 - 开发指南

> 本文档面向开发者，介绍本地开发环境搭建、代码规范、调试技巧、测试方法与 Git 工作流。

## 一、环境要求

| 工具 | 版本 | 用途 |
|------|------|------|
| Python | 3.11+ | 后端 + AI 模块 |
| Node.js | 18+ | 前端 |
| Docker | 24+ | 容器化部署 |
| Docker Compose | v2 | 服务编排 |
| MySQL | 8.0 | 业务数据库（可用 Docker 替代） |
| Redis | 7.x | 缓存（可用 Docker 替代） |
| Git | 2.x | 版本控制 |

## 二、快速开始

### 2.1 一键初始化

Windows PowerShell：

```powershell
# 1. 检查环境依赖
.\scripts\check-env.ps1

# 2. 一键初始化（创建虚拟环境 + 安装依赖）
.\scripts\windows\init-project.ps1

# 3. 配置环境变量
cp backend/.env.example backend/.env
# 编辑 backend/.env 填入数据库密码与 API Key

# 4. 启动基础设施（MySQL/Redis/ChromaDB）
docker-compose -f deploy/docker-compose.yml up -d mysql redis chromadb

# 5. 数据库迁移
cd backend && alembic upgrade head

# 6. 分别启动后端与前端
.\scripts\windows\start-backend.ps1
.\scripts\windows\start-frontend.ps1
```

### 2.2 访问地址

| 服务 | 地址 |
|------|------|
| 前端 | http://localhost:5173 |
| 后端 API 文档 | http://localhost:8000/docs |
| 后端健康检查 | http://localhost:8000/health |

### 2.3 测试账号

| 角色 | 用户名 | 密码 | 权限 |
|------|--------|------|------|
| Boss | boss | 123456 | 全公司数据 |
| Finance | finance | 123456 | 全公司工资（可录入/修改） |
| Employee | employee | 123456 | 仅个人数据 |

## 三、项目结构

```
project/
├── backend/        # FastAPI 后端（四层架构）
├── frontend/       # Vue3 前端
├── rag_kb/         # RAG 知识库与 Dify 工作流
├── deploy/         # 部署配置
├── docs/           # 项目文档
└── scripts/        # 辅助脚本
```

各模块详细结构见 [01-architecture.md](01-architecture.md)。

## 四、后端开发

### 4.1 四层架构约定

严格遵循 **Router → Service → DAO → Model** 分层：

```
Router (api/v1/)     接收请求、参数校验
   ↓
Service (services/)  业务编排、AI 链路调度
   ↓
DAO (dao/)           数据访问、数据权限过滤
   ↓
Model (models/)      ORM 实体
```

**禁止**：
- Router 直接调 DAO
- Service 直接写 SQL
- DAO 含业务判断逻辑

### 4.2 新增接口示例

以「新增部门列表接口」为例：

1. **Model 层**：确认 [user.py](../backend/app/models/user.py) 已有 department 字段
2. **DAO 层**：在 [user_dao.py](../backend/app/dao/user_dao.py) 添加 `list_departments()`
3. **Service 层**：在 [user_service.py](../backend/app/services/user_service.py) 添加 `get_departments()`（可加缓存）
4. **Schema 层**：在 [user.py](../backend/app/schemas/user.py) 添加响应 DTO
5. **Router 层**：在 [users.py](../backend/app/api/v1/users.py) 添加 `GET /users/departments`

### 4.3 配置管理

[config.py](../backend/app/core/config.py) 使用 pydantic-settings，从 `.env` 读取：

```python
class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str
    DEEPSEEK_API_KEY: str
    # ...
    model_config = SettingsConfigDict(env_file=".env")
```

新增配置项时同步更新 [backend/.env.example](../backend/.env.example)。

### 4.4 数据库迁移

```bash
cd backend

# 修改 models/ 下 ORM 后，生成迁移
alembic revision --autogenerate -m "add department field"

# 检查生成的迁移脚本后执行
alembic upgrade head
```

### 4.5 调试技巧

- **日志**：[logging.py](../backend/app/core/logging.py) 使用 loguru，开发环境 DEBUG 级别
- **热重载**：`uvicorn app.main:app --reload` 修改代码自动重启
- **OpenAPI**：访问 `/docs` 直接调试接口
- **SQL 日志**：开发环境开启 SQLAlchemy echo，打印实际 SQL

## 五、前端开发

### 5.1 目录约定

| 目录 | 用途 |
|------|------|
| [views/](../frontend/src/views/) | 页面组件（按模块组织） |
| [components/](../frontend/src/components/) | 可复用组件 |
| [api/](../frontend/src/api/) | 接口请求封装 |
| [stores/](../frontend/src/stores/) | Pinia 状态管理 |
| [router/](../frontend/src/router/) | 路由与守卫 |
| [composables/](../frontend/src/composables/) | 组合式函数 |
| [directives/](../frontend/src/directives/) | 自定义指令（如 v-permission） |

### 5.2 权限控制

- **路由级**：[guards.ts](../frontend/src/router/guards.ts) 全局前置守卫，校验登录态与角色
- **按钮级**：[permission.ts](../frontend/src/directives/permission.ts) 的 `v-permission` 指令
- **接口级**：后端 RBAC 中间件强制校验

```vue
<el-button v-permission="'salary:create'">录入工资</el-button>
```

### 5.3 状态管理

Pinia stores：

| Store | 文件 | 用途 |
|-------|------|------|
| useUserStore | [user.ts](../frontend/src/stores/user.ts) | 用户信息与登录态 |
| usePermissionStore | [permission.ts](../frontend/src/stores/permission.ts) | 权限编码列表 |
| useChatStore | [chat.ts](../frontend/src/stores/chat.ts) | 对话状态与模型切换 |
| useAppStore | [app.ts](../frontend/src/stores/app.ts) | 全局 UI 状态 |

### 5.4 类型检查

```bash
cd frontend
npx vue-tsc --noEmit   # 类型检查
npm run lint            # ESLint
npm run build           # 生产构建
```

## 六、AI 链路开发

### 6.1 云端模型对接

项目使用 DeepSeek-V3 云端模型作为主要 AI 能力，通过 [config.py](../backend/app/core/config.py) 配置 API Key 后即可使用。

### 6.2 RAG 调试

- 向量索引脚本：[rag_kb/scripts/embed_index.py](../rag_kb/scripts/embed_index.py)
- Dify 工作流配置：[rag_kb/dify/workflow.yaml](../rag_kb/dify/workflow.yaml)
- 后端对接：[rag_service.py](../backend/app/services/rag_service.py)

开发阶段可用 Mock 数据替代真实 Dify 调用。

## 七、测试

### 7.1 后端测试

```bash
cd backend
pytest -v                    # 全部测试
pytest tests/test_rbac.py -v # 指定测试文件
pytest --cov=app             # 覆盖率
```

测试文件位于 [backend/tests/](../backend/tests/)：

| 文件 | 测试内容 |
|------|----------|
| [test_auth.py](../backend/tests/test_auth.py) | 登录认证 |
| [test_rbac.py](../backend/tests/test_rbac.py) | RBAC 权限 |
| [test_data_scope.py](../backend/tests/test_data_scope.py) | 数据级权限 |
| [test_sql_guard.py](../backend/tests/test_sql_guard.py) | SQL 安全校验 |
| [test_chat_router.py](../backend/tests/test_chat_router.py) | 模型路由决策 |

### 7.2 前端测试

```bash
cd frontend
npm run test   # 单元测试（vitest）
```

## 八、代码规范

### 8.1 Python

- 格式化：black + isort
- 检查：ruff + mypy
- 配置：[backend/pyproject.toml](../backend/pyproject.toml)

### 8.2 TypeScript / Vue

- 格式化：prettier
- 检查：ESLint + vue-tsc
- 严格模式：[tsconfig.json](../frontend/tsconfig.json)

### 8.3 命名约定

| 类型 | 约定 | 示例 |
|------|------|------|
| Python 文件 | snake_case | `user_service.py` |
| Python 类 | PascalCase | `UserService` |
| Python 函数 | snake_case | `get_user_by_id` |
| Vue 文件 | PascalCase | `UserListView.vue` |
| TS 变量 | camelCase | `userInfo` |
| TS 类型 | PascalCase | `UserInfo` |
| 常量 | UPPER_SNAKE | `MAX_RETRY` |

## 九、Git 工作流

### 9.1 分支策略

| 分支 | 用途 |
|------|------|
| main | 生产分支，保护分支 |
| develop | 开发集成分支 |
| feature/* | 功能分支 |
| fix/* | 修复分支 |

### 9.2 提交规范

```
<type>(<scope>): <subject>

feat(chat): 新增 SSE 流式对话端点
fix(rbac): 修复越权访问问题
docs(api): 更新 API 接口文档
refactor(service): 重构 chat_service 编排逻辑
test(auth): 补充登录认证测试
```

type：feat / fix / docs / refactor / test / chore

## 十、常见问题

### Q1：后端启动报 ModuleNotFoundError

确认虚拟环境已激活且依赖已安装：

```powershell
.\scripts\windows\init-project.ps1
```

### Q2：数据库连接失败

检查 MySQL 容器是否启动：

```bash
docker-compose -f deploy/docker-compose.yml ps mysql
```

### Q3：前端接口跨域

开发环境已在 [vite.config.ts](../frontend/vite.config.ts) 配置 proxy，生产环境由 Nginx 统一代理。

### Q4：ChromaDB 连接失败

确认 chromadb 容器启动且端口 8001 可访问：

```bash
curl http://localhost:8001/api/v1/heartbeat
```

## 十一、阶段开发指引

本框架为骨架级别，对应实施文档 7 阶段：

| 阶段 | 内容 | 涉及模块 |
|------|------|----------|
| 1 | 基础架构与数据库 | ✅ backend + deploy（已完成骨架） |
| 2 | RAG 知识库搭建 | rag_kb |
| 3 | 后端核心接口与记忆 | backend/services |
| 4 | 前端页面与路由交互 | frontend/views |
| 5 | 联调、部署与验收 | 全部 |

每个阶段完成后运行对应测试与评估，达标后进入下一阶段。
