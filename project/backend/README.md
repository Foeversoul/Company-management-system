# 后端服务 - FastAPI

基于 FastAPI 的公司权限管理系统后端，采用 **Router / Service / DAO / Model** 四层架构。

## 目录结构

```
backend/
├── app/
│   ├── main.py              # 应用入口
│   ├── core/                # 基础设施（配置、数据库、安全、日志）
│   ├── models/              # ORM 模型层（8 张表）
│   ├── schemas/             # Pydantic DTO
│   ├── dao/                 # 数据访问层
│   ├── services/            # 业务逻辑层（含 AI 链路核心）
│   ├── api/v1/              # 路由层
│   ├── middlewares/         # 中间件
│   ├── tasks/               # Celery 异步任务
│   └── utils/               # 工具函数
├── alembic/                 # 数据库迁移
├── tests/                   # 测试
├── scripts/                 # 初始化脚本
├── requirements.txt
└── Dockerfile
```

## 快速启动

### 1. 创建虚拟环境并安装依赖
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. 配置环境变量
```powershell
cp .env.example .env
# 编辑 .env 填入数据库密码、API Key 等
```

### 3. 初始化数据库
```powershell
# 方式一：使用 Alembic 迁移
alembic revision --autogenerate -m "init"
alembic upgrade head

# 方式二：直接建表（开发环境）
python scripts/init_db.py

# 写入种子数据
python scripts/seed_data.py
```

### 4. 启动服务
```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000/docs 查看 API 文档。

## 核心架构说明

### 四层调用关系
```
Router → Service → DAO → Model (ORM)
```
- **Router**：仅做参数校验与响应封装，不写业务逻辑
- **Service**：业务编排，调用 DAO 与其他 Service
- **DAO**：纯数据访问，不含业务判断
- **Model**：ORM 定义

### AI 对话链路
```
chat_service（编排）
  ├─ rate_limiter（限流）
  ├─ prompt_guard（注入检测）
  ├─ cache_service（缓存）
  ├─ memory_service（记忆管理）
  ├─ model_router（路由决策）
  │   ├─ cloud_llm_service（云端 DeepSeek-V3）
  │   └─ rag_service（Dify RAG）
  ├─ circuit_breaker（熔断）
  └─ audit_service（审计留痕）
```

## 测试账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| boss | 123456 | 总裁 |
| finance | 123456 | 财务 |
| employee | 123456 | 员工 |

## 运行测试
```powershell
pytest -v
```
