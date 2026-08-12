# 07 - 部署手册

> 本文档描述公司权限管理系统的部署架构、Docker Compose 编排、环境配置、监控告警与运维操作。部署配置位于项目根目录 [docker-compose.yml](../docker-compose.yml) 与 [deploy/](../deploy/)。

## 一、部署架构

```
                    ┌─────────────┐
                    │  Nginx:80   │ ← Dify 独立部署（占用宿主 80，不在本项目 compose 内）
                    └──────┬──────┘
                    ┌──────▼──────┐
                    │  Nginx:8080 │ ← 本项目前端入口
                    └──────┬──────┘
                           │  /api 反向代理
                    ┌──────▼──────┐
                    │  Backend    │
                    │ (FastAPI)   │
                    └─┬───┬───┬───┘
                      ▼   ▼   ▼
                 MySQL   Redis  ChromaDB
                 :3306   :6379   :8001
                      （worker: Celery，Redis 为 broker）
```

监控链路（`--profile monitor` 可选启用）：

```
Backend /api/v1/metrics ──► Prometheus:9090 ──► Grafana:3030
```

## 二、Docker Compose 编排

### 2.1 主编排文件（[docker-compose.yml](../docker-compose.yml)）

| 服务 | 端口 | 数据卷 | 依赖 | 说明 |
|------|------|--------|------|------|
| mysql | 3306 | mysql-data | - | MySQL 8.0，utf8mb4 |
| redis | 6379 | redis-data | - | Redis 7，AOF+RDB |
| chromadb | 8001 | chroma-data | - | 向量库 |
| backend | 8000 | - | mysql, redis, chromadb | FastAPI，本地构建 |
| worker | - | - | redis | Celery 异步摘要，复用 backend 镜像，healthcheck 已禁用 |
| frontend | 8080 | - | backend | Nginx 静态资源，本地构建 |
| prometheus（可选） | 9090 | - | backend | `--profile monitor` 启动 |
| grafana（可选） | 3030 | - | prometheus | `--profile monitor` 启动 |

> **端口说明**：宿主 80 已被**独立部署**的 Dify nginx 反代占用，故前端映射到 8080（见 [docker-compose.yml](../docker-compose.yml) 注释与 [03 - API 规范](03-api-specification.md)）。

### 2.2 启动方式

```bash
# 标准启动（不含监控）
docker-compose up -d

# 含监控（Prometheus / Grafana）
docker-compose --profile monitor up -d

# 指定服务
docker-compose up -d backend frontend
```

### 2.3 网络与数据卷

- 网络：`company-net`（bridge 模式，服务间通过服务名互通）。
- 数据卷：`mysql-data` / `redis-data` / `chroma-data` 持久化。
- **Dify 独立部署**于 `D:\dify\docker`（官方 compose 多组件编排），不纳入本项目 compose，独立数据卷管理。

### 2.4 构建要点

容器**无源码挂载**：backend / frontend / worker 代码变更后必须重新构建镜像才生效：

```bash
docker-compose build backend frontend
docker-compose up -d backend frontend
```

## 三、环境配置

### 3.1 环境变量

复制 [deploy/.env.example](../deploy/.env.example) 为项目根目录 `.env`（compose 自动读取），关键项：

| 变量 | 说明 |
|------|------|
| MYSQL_ROOT_PASSWORD / MYSQL_PASSWORD | 数据库密码 |
| REDIS_PASSWORD | Redis 认证密码 |
| JWT_SECRET_KEY | JWT 签名密钥（≥32 字符随机串） |
| DEEPSEEK_API_KEY | 云端大模型密钥 |
| DIFY_BASE_URL / DIFY_API_KEY | Dify 独立部署地址（`http://host.docker.internal/v1`）与应用密钥 |
| GRAFANA_ADMIN_PASSWORD | Grafana 管理员密码 |

> ⚠️ 密钥必须替换为真实随机值，且 **`.env` 禁止提交到版本库**。

### 3.2 MySQL

[deploy/mysql/conf/my.cnf](../deploy/mysql/conf/my.cnf)：

- 字符集 utf8mb4（容器启动参数同时指定 `--character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci`，避免 Windows 挂载文件权限导致 latin1 兜底）。
- 慢查询日志开启（> 1s）。

### 3.3 Redis

[deploy/redis/redis.conf](../deploy/redis/redis.conf)：AOF + RDB 持久化、512MB 内存上限 + LRU、`requirepass` 强制认证。

### 3.4 前端 Nginx（[frontend/nginx.conf](../frontend/nginx.conf)）

缓存与代理策略：

| 规则 | 行为 |
|------|------|
| `*.html` | **不缓存**（`no-cache, no-store`），保证部署后客户端立即获取最新入口 JS，避免旧 chunk 404 |
| `*.js/css/图片等` | 带内容 hash，`expires 30d` + `Cache-Control: public, immutable` 长期缓存 |
| `/api/` | 反代 backend:8000，`proxy_buffering off`（SSE 流式支持）、`proxy_read_timeout 300s` |
| `/` | history 模式路由回退到 `index.html` |

## 四、镜像构建

### 4.1 后端镜像（[backend/Dockerfile](../backend/Dockerfile)）

`python:3.11-slim` 安装依赖后拷贝代码，CMD 启动 `uvicorn app.main:app`。

### 4.2 前端镜像（[frontend/Dockerfile](../frontend/Dockerfile)）

多阶段构建：`node:18-alpine` 执行 `npm run build` → `nginx:alpine` 托管产物。

## 五、数据库初始化与迁移

- **初始化**：首次部署由 [backend/alembic](../backend/alembic) 执行基线迁移 `0001_initial_schema`（9 表 + 索引，详见 [16 - Alembic 基线](16-alembic-baseline.md)）。

```bash
# 应用迁移
docker run --rm --network project_company-net \
  -e MYSQL_HOST=mysql -e MYSQL_DATABASE=company_auth \
  -e MYSQL_USER=company_app -e MYSQL_PASSWORD=<密码> \
  company-backend:latest alembic upgrade head
```

- **种子数据**：`python scripts/seed_data.py`（幂等，重复执行不报错；`main()` 结束后显式释放连接池，无退出异常）。

## 六、监控告警

### 6.1 Prometheus（[deploy/prometheus/prometheus.yml](../deploy/prometheus/prometheus.yml)）

- backend job 抓取 `/api/v1/metrics`（FastAPI 指标端点，免认证），验证 `up{job="backend"} == 1`。
- 告警规则 [deploy/prometheus/rules/alerts.yml](../deploy/prometheus/rules/alerts.yml)：

| 告警 | 条件 |
|------|------|
| BackendDown | `up{job="backend"} == 0` 持续 1 分钟 |
| HighResponseTime | P95 响应 `> 1.5s` 持续 5 分钟 |
| CircuitBreakerOpen | 云端大模型熔断器开启 |
| MysqlHighConnections | MySQL 连接数 `> 150` 持续 5 分钟 |

> 指标内容详见 [17 - 监控验证](17-a3a4-monitoring-cleanup.md)。

### 6.2 Grafana

- 数据源与仪表盘通过 provisioning 自动配置（[deploy/grafana/](../deploy/grafana/)），无需手工导入。
- 访问 `http://localhost:3030`，管理员密码来自 `.env` 的 `GRAFANA_ADMIN_PASSWORD`。
- 数据源连通性可经代理查询验证：`/api/datasources/proxy/uid/{uid}/api/v1/query?query=up`。

## 七、部署流程

### 7.1 首次部署

```bash
# 1. 配置环境变量
copy deploy\.env.example .env
# 编辑 .env 填入真实密码与 API Key

# 2. 构建并启动（含监控）
docker-compose build
docker-compose --profile monitor up -d

# 3. 检查状态与健康
docker-compose ps
curl http://localhost:8000/api/v1/health

# 4. 数据库迁移（空库场景）
#    在 backend 容器内执行 alembic upgrade head

# 5. 写入种子数据
docker exec company-backend python scripts/seed_data.py
```

### 7.2 更新部署

```bash
docker-compose build backend frontend
docker-compose up -d backend frontend
# 数据库变更需先执行迁移
docker exec company-backend alembic upgrade head
```

### 7.3 回滚

```bash
# 镜像级
docker-compose up -d --no-deps backend:<previous_tag>
# 数据库级
docker exec company-backend alembic downgrade -1
```

## 八、运维操作

### 8.1 日志

```bash
docker-compose logs -f --tail=100 backend
docker-compose logs -f worker
```

### 8.2 备份

```bash
docker exec company-mysql mysqldump -uroot -p${MYSQL_ROOT_PASSWORD} company_auth > backup_$(date +%Y%m%d).sql
```

### 8.3 清理

```bash
docker-compose down        # 停止容器（保留数据卷）
docker-compose down -v     # ⚠️ 同时删除数据卷（不可恢复）
```

## 九、常见模块运维要点

### 9.1 公告中心（C2）

- 权限语义：`boss` / `finance` 可发布与变更状态；`employee` 仅可见已发布公告。
- 前端发布按钮、下架/重新发布流转与后端权限矩阵一致，已在 [15 - 模块测试报告](15-c2c3c4-test-report.md) 中验证。

### 9.2 工资模块（C3）

- 数据权限：`employee` 仅本人记录；`finance` / `boss` 全公司。
- **重复创建防重**：同员工同月份工资唯一键冲突时后端返回 400 友好提示（不再 500），见 [salary_service.py](../backend/app/services/salary_service.py)。
- 时间戳统一 `now_cn()`（东八区），避免与 MySQL UTC 混用造成 8 小时偏差。

### 9.3 Celery Worker

- worker 复用 backend 镜像，`healthcheck: disable`（镜像自带针对 HTTP 的检查不适用于 Celery，详见 [17 - 监控验证](17-a3a4-monitoring-cleanup.md)）。
- 验证任务状态：`docker exec company-worker celery -A app.tasks.celery_app status`。

## 十、资源建议

| 服务 | CPU | 内存 | 磁盘 |
|------|-----|------|------|
| MySQL | 2 核 | 2GB | 20GB |
| Redis | 1 核 | 512MB | 1GB |
| ChromaDB | 1 核 | 1GB | 5GB |
| Backend | 2 核 | 1GB | - |
| Worker | 1 核 | 512MB | - |
| Frontend | 0.5 核 | 256MB | - |
| Prometheus / Grafana | 0.5 核 | 256MB | 1GB |

**生产环境最低配置**：4 核 CPU / 8GB 内存 / 50GB 磁盘；本地部署 vLLM 需 NVIDIA GPU（显存 ≥ 8GB）。

## 十一、相关文档

- [03 - API 规范](03-api-specification.md)
- [04 - 安全设计](04-security-design.md)
- [06 - 测试方案](06-test-strategy.md)
- [09 - CI/CD](09-ci-cd.md)
