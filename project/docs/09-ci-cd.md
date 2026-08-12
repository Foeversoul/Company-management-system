# 09 - CI/CD 方案

> 本文档描述项目的持续集成/持续部署建议方案。当前仓库**尚未接入 CI 平台**，本文档作为实施蓝图，供接入 GitHub Actions / GitLab CI / 自建 Runner 时参考。

## 一、现状

- 后端：FastAPI + pytest（97 用例）+ Alembic 迁移。
- 前端：Vue3 + vitest（C5 交付，`npm test` / `test:report` / `test:coverage` 已就绪）。
- 部署：Docker Compose 编排（6 服务 + `--profile monitor` 监控），Dify 独立部署。

## 二、流水线设计（阶段划分）

```
┌──────┐ ┌──────┐ ┌────────┐ ┌──────────┐ ┌──────────────┐ ┌───────────┐
│ Lint │→│ 单元 │→│ 集成   │→│ 构建镜像 │→│ 部署（compose）│→│ 冒烟验证   │
└──────┘ └──────┘ └────────┘ └──────────┘ └──────────────┘ └───────────┘
```

| 阶段 | 内容 | 命令 |
|------|------|------|
| 1. 静态检查 | 前端类型检查 / 后端 lint | `vue-tsc --noEmit` |
| 2. 单元测试 | 后端 pytest + 前端 vitest | `pytest tests/ --ignore=tests/test_rag_load.py`；`npm test` |
| 3. 集成测试 | API 端到端断言 + AI 路由 e2e | `tests/e2e_api_test.ps1`；`pytest tests/test_e2e_router.py -m e2e` |
| 4. 构建 | 生成镜像并推送镜像仓库 | `docker-compose build backend frontend` |
| 5. 部署 | 目标主机执行 compose up | `docker-compose --profile monitor up -d` |
| 6. 冒烟 | 健康检查 + 监控指标 | `curl /api/v1/health`；查询 Prometheus `up{job="backend"}` |

## 三、CI 示例（GitHub Actions）

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:

jobs:
  backend-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install backend deps
        run: pip install -r backend/requirements-dev.txt
      - name: Run pytest
        working-directory: backend
        run: pytest tests/ --ignore=tests/test_rag_load.py -q

  frontend-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "18"
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - name: Install frontend deps
        working-directory: frontend
        run: npm install --registry=https://registry.npmmirror.com
      - name: Type check
        working-directory: frontend
        run: npx vue-tsc --noEmit
      - name: Run vitest
        working-directory: frontend
        run: npm test
      - name: Upload JUnit report
        uses: actions/upload-artifact@v4
        if: always()
        with:
          name: frontend-test-results
          path: frontend/test-results/junit.xml

  deploy:
    needs: [backend-test, frontend-test]
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, linux]
    steps:
      - uses: actions/checkout@v4
      - name: Build & deploy
        run: |
          docker-compose build backend frontend
          docker-compose up -d backend frontend
      - name: Smoke test
        run: |
          curl -fsS http://localhost:8000/api/v1/health
          curl -fsS http://localhost:8000/api/v1/metrics | grep -q http_requests_total
```

## 四、部署注意事项

1. **数据库变更**：发布前在目标库执行 `alembic upgrade head`（迁移基线见 [16 - Alembic 基线](16-alembic-baseline.md)）。
2. **容器无源码挂载**：backend/frontend 代码变更必须 `docker-compose build` 后 `up -d` 生效。
3. **监控随发**：建议以 `--profile monitor` 常驻 Prometheus/Grafana，上线后校验 `up{job="backend"}` 与 P95 响应告警（[17 - 监控验证](17-a3a4-monitoring-cleanup.md)）。
4. **Dify 独立部署**：不纳入本项目 compose，独立目录 `D:\dify\docker` 编排，占用宿主 80 端口（前端映射 8080）。
5. **凭据管理**：`.env` 不入库；密钥（JWT_SECRET / REDIS_PASSWORD / API Key）由 CI 密钥仓库注入。

## 五、回滚策略

- 镜像级：`docker-compose up -d --no-deps backend:<previous_tag>`。
- 数据库级：`alembic downgrade -1`（迁移基线保证可降级）。

## 六、相关文档

- [06 - 测试方案](06-test-strategy.md)：各阶段测试命令与质量门禁
- [07 - 部署手册](07-deployment.md)：部署流程与运维
- [08 - 开发规范](08-development.md)：编码规范
