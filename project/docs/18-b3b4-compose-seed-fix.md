# B3 Compose 警告清理 + B4 Seed 脚本修复

## 一、概述

| 项目 | 内容 |
|------|------|
| 任务 | B3：处理 compose `version` 属性过时警告；B4：修复 seed_data.py 退出异常 |
| 完成时间 | 2026-08-11 |
| 涉及文件 | `project/docker-compose.yml`、`project/backend/scripts/seed_data.py` |
| 验证环境 | Windows 主机 + Docker Compose（backend 容器内执行 seed 脚本） |

## 二、B3 compose `version` 属性过时警告

### 2.1 问题

每次执行 `docker compose` 命令均提示：

```
docker-compose.yml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
```

`version` 属性自 Docker Compose V2 起被自动忽略，属无用残留配置，且制造噪音。

### 2.2 修复

移除 [docker-compose.yml](../../project/docker-compose.yml) 顶部的 `version: "3.9"` 行。

### 2.3 验证

```
docker-compose config -q → exit 0，无任何警告输出
```

## 三、B4 seed_data.py 退出异常

### 3.1 问题

`python scripts/seed_data.py` 执行完成后抛出：

```
Event loop is closed
```

成因：`asyncio.run(main())` 在协程结束时立即关闭事件循环，而 SQLAlchemy 异步引擎连接池中残留的连接在其后清理时，底层驱动回调绑定到已关闭的循环，触发无害但扰人的异常。

### 3.2 修复与优化

| 变更 | 说明 |
|------|------|
| `await engine.dispose()` | `main()` 在 `finally` 中显式释放数据库连接池，确保退出事件循环前连接已干净关闭，从根源消除 `Event loop is closed` |
| `now_cn()` 统一时区 | 公告 `publish_time` 由 `datetime.now()` 改为 `app.utils.time_utils.now_cn()`，与项目其余时间戳同源（东八区），符合工程规范 |
| 移除未使用导入 | 删除 `Permission` / `RolePermission` 两个未引用的模型导入，提升可读性 |

### 3.3 验证

在 backend 容器内重复运行（数据已存在场景，验证幂等）：

```
docker exec company-backend python scripts/seed_data.py
→ 角色/用户/公告均输出"已存在"，日志正常，退出码 0，无 Event loop is closed
```

## 四、总结

- **B3**：compose 警告彻底消除，`config` 校验干净通过；
- **B4**：seed 脚本退出异常根除（连接池显式释放），顺带完成时区统一与冗余导入清理，脚本幂等可重复执行。
