# 01 - 系统架构设计

> 本文档描述公司权限管理系统的整体架构、分层职责、AI 链路编排与双模型路由策略，作为后续开发与维护的架构蓝本。

## 一、系统全景

系统采用 **前后端分离 + AI 编排层 + 双模型路由 + RAG 增强** 的总体架构，通过 Docker Compose 编排 6 个核心服务。

```
┌──────────────────────────────────────────────────────────────┐
│                      浏览器（Vue3 SPA）                       │
└──────────────┬─────────────────────────────────┬─────────────┘
               │ HTTPS                           │ SSE 流式
┌──────────────▼─────────────────────────────────▼─────────────┐
│                    Nginx 反向代理 (80)                        │
└──────────────┬──────────────────────────────────────────────┘
               │
   ┌───────────┴────────────┐
   │                        │
   ▼                        ▼
┌──────────────┐   ┌──────────────────────────────────────────┐
│  Frontend    │   │            Backend (FastAPI)              │
│  Vue3+Vite   │   │  ┌──────────────────────────────────────┐ │
│              │   │  │  Middlewares: 认证/RBAC/审计/限流     │ │
│              │   │  ├──────────────────────────────────────┤ │
│              │   │  │  Router 层 (api/v1)                  │ │
│              │   │  ├──────────────────────────────────────┤ │
│              │   │  │  Service 层 (chat_service 编排中心)   │ │
│              │   │  ├──────────────────────────────────────┤ │
│              │   │  │  DAO 层 (数据访问 + 数据权限过滤)     │ │
│              │   │  ├──────────────────────────────────────┤ │
│              │   │  │  Model 层 (SQLAlchemy ORM)           │ │
│              │   │  └──────────────────────────────────────┘ │
└──────────────┘   └─────┬───────────┬───────────┬────────────┘
                         │           │           │
              ┌──────────▼──┐  ┌─────▼─────┐ ┌───▼──────────┐
              │  MySQL 8.0  │  │ Redis 7   │ │ ChromaDB     │
              │  业务数据    │  │ 缓存/记忆  │ │ 向量检索     │
              └─────────────┘  └───────────┘ └──────┬───────┘
                                                     │
                              ┌──────────────────────▼──────────┐
                              │  AI 链路（双模型路由 + RAG）    │
                              │  ┌─────────────┐ ┌───────────┐  │
                              │  │ 本地微调模型 │ │ 云端大模型 │  │
                              │  │ DeepSeek    │ │ DeepSeek  │  │
                              │  │ 0.5B (vLLM) │ │ V3 API    │  │
                              │  └─────────────┘ └───────────┘  │
                              │  ┌───────────────────────────┐  │
                              │  │  Dify RAG 工作流          │  │
                              │  └───────────────────────────┘  │
                              └─────────────────────────────────┘
```

## 二、后端四层架构

严格遵循 **Router → Service → DAO → Model** 分层，层间单向依赖，禁止跨层调用。

| 层级 | 目录 | 职责 | 关键约定 |
|------|------|------|----------|
| Router | [app/api/v1/](../backend/app/api/v1/) | 接收请求、参数校验、调用 Service、返回统一响应 | 不直接调 DAO；薄层 |
| Service | [app/services/](../backend/app/services/) | 业务逻辑编排、AI 链路调度、事务控制 | 不直接写 SQL |
| DAO | [app/dao/](../backend/app/dao/) | 数据访问、SQL 构造、数据权限过滤 | 不含业务判断 |
| Model | [app/models/](../backend/app/models/) | ORM 实体定义、表结构映射 | 仅定义字段与关系 |

### 2.1 请求流转示例

以「查询工资」为例：

1. `POST /api/v1/chat`（[chat.py](../backend/app/api/v1/chat.py)）接收消息
2. `chat_service.chat()`（[chat_service.py](../backend/app/services/chat_service.py)）编排全流程
3. `model_router.route()` 决策路由到本地模型
4. `local_llm_service` 提取操作参数 → `sql_guard` 校验 SQL 安全
5. `salary_dao` 经 `data_scope.apply_scope()` 注入数据权限后查询
6. 结果写入 `chat_records` 与 `operation_logs` 审计

### 2.2 统一响应格式

所有 API 返回 [response.py](../backend/app/core/response.py) 定义的统一结构：

```json
{
  "code": 0,
  "message": "success",
  "data": { ... }
}
```

## 三、AI 链路编排

[chat_service.py](../backend/app/services/chat_service.py) 作为编排中心，串联 10 个步骤：

```
1. 限流检查 (rate_limiter)
2. Prompt 注入检测 (prompt_guard)
3. 查询缓存 (cache_service 三级缓存)
4. 取记忆上下文 (memory_service 5 轮滑动窗口)
5. 模型路由决策 (model_router 第一层关键词)
6. 调用对应 LLM (_dispatch 分发)
7. 置信度校验 (本地模型 < 0.8 转云端)
8. 写入记忆与审计 (chat_record_dao + operation_log_dao)
9. 摘要生成 (summary_service 每 3 轮)
10. 更新缓存 (cache_service)
```

### 3.1 三个 LLM 服务解耦

| 服务 | 文件 | 职责 | 可替换性 |
|------|------|------|----------|
| 本地模型 | [local_llm_service.py](../backend/app/services/local_llm_service.py) | 结构化操作参数提取 | vLLM 部署的微调模型 |
| 云端模型 | [cloud_llm_service.py](../backend/app/services/cloud_llm_service.py) | 开放问答 + 流式输出 | DeepSeek-V3 API |
| RAG | [rag_service.py](../backend/app/services/rag_service.py) | 制度咨询 + 知识检索 | Dify 工作流 |

## 四、双模型路由策略

[model_router.py](../backend/app/services/model_router.py) 实现两层路由，**仅做决策不执行调用**，保持职责单一。

### 4.1 第一层：关键词规则

```
开放问答关键词（为什么/怎么/制度/规定...） → RAG 流程
结构化操作关键词（查询/修改/工资/员工...） → 本地模型
未命中 → 默认云端大模型
```

### 4.2 第二层：置信度校验

本地模型输出后，若 `confidence < 0.8`（[config.py](../backend/app/core/config.py) 中 `LOCAL_MODEL_CONFIDENCE_THRESHOLD`），自动转发云端二次确认，保证复杂场景的准确性。

### 4.3 路由目标枚举

```python
class RouteTarget(str, Enum):
    LOCAL = "local"   # 本地微调模型（结构化操作）
    CLOUD = "cloud"   # 云端大模型（开放问答）
    RAG = "rag"       # Dify RAG（制度咨询）
```

## 五、数据级权限控制

所有涉及 `user_id` 的查询必经 [data_scope.py](../backend/app/services/data_scope.py) 的 `apply_scope()` 注入过滤条件，实现 RBAC 数据隔离：

| 角色 | role_code | 数据范围 |
|------|-----------|----------|
| 老板 | boss | 全公司所有数据 |
| 财务 | finance | 全公司工资数据（可录入/修改） |
| 员工 | employee | 仅个人数据 |

## 六、Docker 服务编排

[deploy/docker-compose.yml](../deploy/docker-compose.yml) 定义 6 个服务：

| 服务 | 镜像 | 端口 | 依赖 |
|------|------|------|------|
| mysql | mysql:8.0 | 3306 | - |
| redis | redis:7-alpine | 6379 | - |
| chromadb | chromadb/chroma:0.4.24 | 8001 | - |
| backend | 本地构建 | 8000 | mysql, redis, chromadb |
| dify | langgenius/dify-community | 3000 | - |
| frontend | 本地构建(nginx) | 80 | backend |

网络：`company-net` bridge；数据卷：`mysql-data` / `redis-data` / `chroma-data`。

## 七、技术选型依据

| 决策点 | 选择 | 依据 |
|--------|------|------|
| 后端框架 | FastAPI 异步 | 高并发 + 自动 OpenAPI 文档 |
| ORM | SQLAlchemy 2.0 异步 + aiomysql | FastAPI 异步生态标准 |
| 配置管理 | pydantic-settings + .env | 类型安全 + 环境隔离 |
| 任务队列 | Celery + Redis broker | 异步摘要生成 |
| 日志 | Loguru | 结构化日志 + 轮转 |
| 向量库 | ChromaDB | 轻量本地部署 |
| 嵌入模型 | BAAI/bge-small-zh | 中文语义检索效果好 |

## 八、后续开发指引

本框架为骨架级别，后续按 7 阶段逐步填充：

1. **阶段四**：实现 [chat_service.py](../backend/app/services/chat_service.py) 中各 LLM 服务的真实调用逻辑
2. **阶段五**：完善前端页面交互与路由守卫
3. **阶段七**：联调双模型路由阈值与 RAG 召回效果

详见 [08-development.md](08-development.md)。
