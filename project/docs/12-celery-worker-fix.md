# A1 问题解决记录：Celery 后台任务未部署

> **任务编号**：A1（来源：[项目剩余任务与交付物清单](../../准备工作/项目剩余任务与交付物清单.md)）
> **解决日期**：2026-08-11
> **状态**：✅ 已修复并验证通过

---

## 一、问题描述

后端已实现 Celery 任务（`chat.process_message` / `chat.generate_summary`），但 `docker-compose.yml` 中**没有 worker 服务**，任务从未运行。对话摘要本应后台异步生成，实际却在请求内同步 `await` 执行（`summary_service.maybe_summarize`），阻塞响应链路。

## 二、根因分析

| 因素 | 说明 |
|------|------|
| worker 服务缺失 | compose 仅含 mysql/redis/chromadb/backend/dify/frontend，无 Celery worker |
| 任务未注册 | `celery_app.py` 未配置 `include`，worker 启动后 `[tasks]` 列表为空 |
| 任务为空壳 | `generate_summary_task` 为 TODO 占位（仅返回 `"summary": "pending"`），无调用点 |
| 摘要同步执行 | `chat_service` 在请求内 `await maybe_summarize()`，占用请求时间 |

## 三、解决方案

1. **compose 新增 `worker` 服务**：复用 backend 镜像，启动命令 `celery -A app.tasks.celery_app worker --concurrency=2`，依赖 Redis（broker/backend）；
2. **注册任务**：`celery_app.py` 增加 `include=["app.tasks.chat_tasks", "app.tasks.summary_tasks"]`；
3. **真实实现摘要任务**：`generate_summary_task` 调用 `memory_service` + `cloud_llm_service` 完成摘要生成；worker 进程内使用**常驻事件循环**（lru_cache 单例），复用 Redis/HTTP 连接，避免跨 loop 复用问题；
4. **接入业务**：`chat_service` 新增 `_trigger_summarize`，将两处摘要调用改为 `generate_summary_task.delay()` 后台触发；worker 不可用时 `try/except` 回退同步 `maybe_summarize`，保证功能不丢。

## 四、实施改动

| 文件 | 改动 |
|------|------|
| [docker-compose.yml](../docker-compose.yml) | 新增 `worker` 服务（4.1 节）；头部服务数注释同步更新 |
| [celery_app.py](../backend/app/tasks/celery_app.py) | `Celery(...)` 增加 `include` 声明任务模块 |
| [summary_tasks.py](../backend/app/tasks/summary_tasks.py) | 完整实现 `generate_summary_task`（常驻事件循环 + 摘要核心逻辑） |
| [chat_service.py](../backend/app/services/chat_service.py) | 新增 `_trigger_summarize`（delay 优先 + 同步回退）；非流式/流式两处摘要调用替换 |

## 五、验证结果

### 5.1 Worker 启动与任务注册

```
Connected to redis://:**@redis:6379/0          # broker 连通 ✅
  . chat.generate_summary                        # 任务注册 ✅
  . chat.process_message
celery@... ready.                                # worker 就绪 ✅
```

### 5.2 端到端摘要链路（经管理系统 API）

| 步骤 | 结果 |
|------|------|
| 连续 4 轮对话（同一会话） | HTTP 200 ✅ |
| worker 接收任务 | `Task chat.generate_summary[...] received` ✅ |
| 轮数判断（每 3 轮一次） | 第 1~3 轮 `summary=None`，第 4 轮触发 ✅ |
| 摘要生成 | worker 日志 `会话 celery-test-session 已生成摘要: **摘要**：用户咨询员工请假规定及加班费计算…` ✅ |
| 摘要持久化 | Redis `chat:summary:celery-test-session` 已存储摘要文本 ✅ |
| 任务耗时 | 1.13s（后台执行，未阻塞请求响应）✅ |

### 5.3 回退机制

`_trigger_summarize` 捕获 Celery 投递异常并回退同步 `maybe_summarize`，worker 故障时摘要功能不中断。

## 六、遗留数据处理

- 删除测试会话 Redis key（`chat:session` / `chat:rounds` / `chat:summary`）；
- 删除测试产生的 `operation_logs` 记录（3 条）。

## 七、注意事项

- worker 镜像与 backend 同源（同 Dockerfile），代码更新后需同时重建二者；
- `chat.process_message` 仍为占位任务（无业务调用点），保留作为后续异步对话处理扩展点；
- 摘要任务依赖云端 DeepSeek（`DEEPSEEK_API_KEY`），worker 环境变量与 backend 一致（`env_file` + `REDIS_HOST` 等）。

## 八、相关文件

- 部署：`docker-compose.yml`（worker 服务）
- 代码：`backend/app/tasks/celery_app.py`、`backend/app/tasks/summary_tasks.py`、`backend/app/services/chat_service.py`
