# 部署运维配置

本目录包含公司权限管理系统的全部部署运维配置。

## 目录结构

```
deploy/
├── docker-compose.yml          # 部署编排说明（实际用根目录 docker-compose.yml）
├── docker-compose.dev.yml      # 开发环境覆盖
├── docker-compose.prod.yml     # 生产环境覆盖
├── .env.example                # 部署环境变量模板
├── docker/
│   ├── nginx/nginx.conf        # 主 Nginx 反向代理配置
│   ├── backend.Dockerfile      # 后端镜像构建说明
│   └── frontend.Dockerfile     # 前端镜像构建说明
├── mysql/
│   ├── init/                   # 数据库初始化 SQL（Docker 自动执行）
│   │   ├── 01_schema.sql       # 8 张表建表
│   │   ├── 02_indexes.sql      # 补充索引
│   │   └── 03_seed_data.sql    # 种子数据
│   └── conf/my.cnf             # MySQL 配置
├── redis/redis.conf            # Redis 配置
├── prometheus/
│   ├── prometheus.yml          # 采集配置
│   └── rules/alerts.yml        # 告警规则
└── grafana/
    ├── dashboards/             # 仪表盘配置
    └── datasources/            # 数据源配置
```

## 快速部署

### 1. 准备环境变量
```powershell
cd ..  # 回到项目根目录
cp .env.example .env
# 编辑 .env 填入实际密码与 API Key
```

### 2. 启动全部服务
```powershell
# 基础服务（MySQL/Redis/ChromaDB/Backend/Frontend）
docker-compose up -d

# 含监控（Prometheus/Grafana）
docker-compose --profile monitor up -d
```

### 3. 查看服务状态
```powershell
docker-compose ps
docker-compose logs -f backend  # 查看后端日志
```

### 4. 服务访问地址
| 服务 | 地址 | 说明 |
|------|------|------|
| 前端 | http://localhost:8080 | Nginx 静态资源 |
| 后端 API | http://localhost:8000/docs | Swagger 文档 |
| MySQL | localhost:3306 | 数据库 |
| Redis | localhost:6379 | 缓存 |
| ChromaDB | localhost:8001 | 向量库 |
| Dify | http://localhost | RAG 工作流（独立部署于 `D:\dify\docker`，经宿主 80 反代） |
| Prometheus | http://localhost:9090 | 指标采集 |
| Grafana | http://localhost:3030 | 可视化大盘 |

## 环境覆盖

```powershell
# 开发环境（挂载源码、开启调试）
docker-compose -f docker-compose.yml -f deploy/docker-compose.dev.yml up -d

# 生产环境（关闭调试、多 worker）
docker-compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d
```

## 数据备份

- **MySQL**：每日全量备份
  ```powershell
  docker exec company-mysql mysqldump -uroot -p$MYSQL_ROOT_PASSWORD company_auth > backup_$(date +%Y%m%d).sql
  ```
- **ChromaDB**：每周备份 `chroma-data` 数据卷
- **Redis**：已开启 RDB 持久化，数据卷 `redis-data` 持久化到宿主机

## 版本回滚

采用蓝绿部署，出现问题 1 分钟内切换：
```powershell
# 回滚到上一版本镜像
docker-compose down
docker tag company-backend:prev company-backend:latest
docker-compose up -d
```
