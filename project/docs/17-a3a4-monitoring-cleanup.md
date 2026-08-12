# A3 监控 Profile 启动验证 + A4 Compose 骨架清理

## 一、概述

| 项目 | 内容 |
|------|------|
| 任务 | A3：实施并验证 Profile 启动监控功能；A4：compose 骨架代码系统性清理 |
| 完成时间 | 2026-08-11 |
| 测试环境 | Windows 主机 + Docker Compose（MySQL 8.0 / Redis 7 / ChromaDB / FastAPI / Nginx 前端 / Prometheus / Grafana） |
| 监控地址 | Prometheus http://localhost:9090 ｜ Grafana http://localhost:3030（admin / 见 `.env`） |
| 业务地址 | 前端 http://localhost:8080 ｜ 后端 http://localhost:8000 |

## 二、A3 监控 Profile 启动验证

### 2.1 现状分析

原 `deploy/prometheus/prometheus.yml` 中 backend 抓取路径误配为 `/api/v1/health`（无指标内容）；告警规则 `deploy/prometheus/rules/alerts.yml` 依赖的 `http_request_duration_seconds_bucket`、`circuit_breaker_open` 等指标在后端**从未实现**。`--profile monitor` 虽已编排 Prometheus / Grafana 服务，但从未实际启动验证。

### 2.2 监控机制实施

| 文件 | 说明 |
|------|------|
| `backend/app/core/metrics.py`（新增） | 集中定义指标：`http_requests_total`（method/路由模板/status 标签）、`http_request_duration_seconds` 直方图（bucket 满足告警 P95 阈值计算）、`circuit_breaker_open` / `circuit_breaker_failures`、`ai_active_provider`；`refresh_state_gauges()` 在抓取时实时刷新状态类 Gauge |
| `backend/app/middlewares/metrics_middleware.py`（新增） | 请求耗时与计数采集中间件；路由标签取匹配后的 `route.path` 模板（动态 ID 不膨胀标签基数），未匹配路径降级为前两段；`/metrics` 与文档端点自排除 |
| `backend/app/api/v1/metrics.py`（新增） | `GET /api/v1/metrics` 端点，刷新状态 Gauge 后输出 Prometheus 文本格式（免认证） |
| `backend/app/main.py`（修改） | 注册 `MetricsMiddleware`（最后注册、最外层执行，覆盖全部请求含 401/403） |
| `backend/app/api/v1/router.py`（修改） | 挂载 metrics 路由 |
| `backend/app/middlewares/auth_middleware.py`（修改） | `/api/v1/metrics` 加入认证白名单 |
| `deploy/prometheus/prometheus.yml`（修改） | backend job 抓取路径改为 `/api/v1/metrics` |

### 2.3 单元测试（`tests/test_metrics.py`，15 条全通过）

| 用例组 | 用例数 | 覆盖点 |
|--------|:------:|--------|
| TestMetricsRender | 2 | 隔离 registry 渲染含全部核心指标名；未观测 Counter 不输出标签 |
| TestHttpMetrics | 2 | 计数器标签观测递增；直方图 sum/bucket 计数更新 |
| TestRoutePath | 4 | 路由模板提取；未匹配降级前两段 / 单段 / 根路径 |
| TestRefreshStateGauges | 4 | 熔断关闭/开启状态映射；AI 提供商编码（auto/cloud/dify/未知）；Redis 异常兜底为 0 不抛错 |
| TestMetricsEndpoint | 3 | 端点 200 + text/plain；免认证访问；抓取后业务请求计数可见 |

```
tests/test_metrics.py: 15 passed
全量回归：97 passed in 1.94s（原有 82 用例 + 新增 15，无回归）
```

### 2.4 端到端验证结果

| 验证项 | 方法 | 结果 |
|--------|------|------|
| `/api/v1/metrics` 输出 | `curl http://localhost:8000/api/v1/metrics` | 含 `http_requests_total`、`http_request_duration_seconds_bucket`、`circuit_breaker_open`、`ai_active_provider` 等全部核心指标 |
| Prometheus 抓取 | `query=up{job="backend"}` | `value: "1"`（backend 在线被抓取） |
| 请求计数准确 | 登录（200）+ 健康检查后查询 | GET /health 200 计数、POST /login 422 均按路由模板+status 统计 |
| 状态实时性 | Redis 写入 `ai_service:active_provider=cloud` 再抓取 | `ai_active_provider 2.0`；恢复 `auto` 后 `1.0`（每次抓取前实时刷新） |
| Grafana 数据源 | Basic Auth 查询 `/api/datasources` | Prometheus 数据源已 provisioning（uid=PBFA97CFB590B2093, isDefault） |
| Grafana 端到端 | `/api/datasources/proxy/uid/{uid}/api/v1/query?query=up` | `up{job="backend"}=1`，数据源→Prometheus→backend 全链路打通 |
| 性能 | 10 次抓取耗时统计 | 平均 **7.23ms** / 最大 9.01ms（远低于 1.5s 告警阈值），payload 约 5.4KB |

## 三、A4 Compose 骨架清理

### 3.1 清理内容

| 清理项 | 说明 |
|--------|------|
| 移除 `dify` 单容器骨架服务 | `langgenius/dify-web` 单容器为无用残留（实际 Dify 独立部署于 `D:\dify\docker`），易造成"compose 中已有 Dify"的误解，已整体删除 |
| 移除 `dify-data` 卷 | 随 dify 服务一并删除，无数据依赖 |
| 更新头部注释 | 服务数 7→6，说明监控组件通过 `--profile monitor` 可选启动 |
| 服务注释重新编号 | 原"5. Dify / 6. 前端 / 7. Prometheus / 8. Grafana" → "5. 前端 / 6. Prometheus / 7. Grafana" |
| 前端端口注释修正 | 明确 80 端口由**独立部署**的 Dify nginx 占用（消除歧义） |
| worker 禁用镜像自带 HTTP healthcheck | worker 复用 backend 镜像继承 `curl /api/v1/health` 健康检查，但 Celery 不提供 Web 端口导致**长期误报 unhealthy**，现以 `healthcheck: disable: true` 修复 |

### 3.2 验证结果

| 验证项 | 结果 |
|--------|------|
| `docker-compose config` | exit 0，语法有效，服务列表 6 个（mysql/redis/chromadb/backend/worker/frontend），dify 已不在 |
| 服务完整性 | 6 个业务容器全部运行正常，backend/frontend HTTP 200 |
| worker 健康状态 | 由 `unhealthy` → 正常，`celery status` 返回 `1 node online` |
| 监控服务 | prometheus/grafana 正常（--profile monitor） |

## 四、总结

- **A3**：后端监控指标体系已从"空配置"落地为可抓取、可告警、可观测的完整链路，实测数据准确（请求计数/耗时、熔断器状态、AI 提供商实时刷新），性能开销极小（单次抓取约 7ms），并通过 15 个新增单元测试与全量 97 用例回归。
- **A4**：compose 骨架已清理至与真实部署一致（Dify 独立部署），并顺带修复 worker 健康检查误报问题，配置通过校验且所有服务运行正常。
