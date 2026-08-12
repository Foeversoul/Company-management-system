# B1 问题解决记录：AI 接口限流 429 过严

> **任务编号**：B1（来源：[项目剩余任务与交付物清单](../../准备工作/项目剩余任务与交付物清单.md)）
> **解决日期**：2026-08-11
> **状态**：✅ 已修复并验证通过

---

## 一、问题描述

限流中间件对所有已登录用户的接口使用**单一计数器**（默认每分钟 10 次），聊天、工资查询、公告列表、AI 服务切换等接口互相挤占配额。浏览器回归测试中频繁触发 `429 请求过于频繁，每分钟最多 10 次`，严重影响正常使用体验。

## 二、根因分析

| 因素 | 说明 |
|------|------|
| 单一计数器 | `rate_limit:{user_id}` 一个 key 统计所有接口，聊天 + 查询 + 写操作共用 10 次/分钟配额 |
| 一刀切上限 | AI 对话（SSE 流式仅计一次请求）与高频查询类接口共用严格上限 |
| 无分级 | 读接口与写操作、AI 对话无差异化配置 |

## 三、解决方案：分级限流

按接口类型分组，**每组独立计数键 + 独立上限**，互不挤占：

| 分组 | 覆盖接口 | 上限 | 设计理由 |
|------|----------|------|----------|
| `chat` | `/api/v1/chat/*`（send/stream/models） | 30 次/分 | AI 对话为核心功能，SSE 流式仅计一次请求 |
| `read` | 全部 GET 查询接口（工资/公告/审计/状态等） | 60 次/分 | 正常浏览查询频率远低于此 |
| `write` | 非 chat 的 POST/PUT/DELETE（切换/公告管理/用户管理等） | 10 次/分 | 管理动作低频且敏感，保持严格 |

另将窗口 TTL 提取为配置 `RATE_LIMIT_WINDOW=60`；登录、健康检查等保持白名单跳过。

## 四、实施改动

| 文件 | 改动 |
|------|------|
| [config.py](../backend/app/core/config.py) | 新增 `RATE_LIMIT_WINDOW`、`RATE_LIMIT_READ_PER_MINUTE`、`RATE_LIMIT_CHAT_PER_MINUTE` 配置 |
| [rate_limiter.py](../backend/app/services/rate_limiter.py) | `check_rate_limit` 新增 `scope` 参数，计数键升级为 `rate_limit:{user_id}:{scope}`，TTL 取配置；Lua 原子脚本保持不变 |
| [rate_limit_middleware.py](../backend/app/middlewares/rate_limit_middleware.py) | 新增 `_resolve_rate_rule`：chat 前缀 → chat 组；GET → read 组；其余 → write 组 |

> 关键原则（沿用项目约定）：Redis Lua 脚本原子执行 `incr + 首次 expire`，避免 key 永不过期导致用户被永久限流。

## 五、验证结果

### 5.1 分级限流验证（[verify_rate_limit.py](file:///D:/dify/docker/verify_rate_limit.py)）

| 用例 | 预期 | 实际 | 结果 |
|------|------|------|------|
| chat 组（GET /chat/models） | 第 31 次起 429 | 第 31 次 | ✅ |
| 独立性（chat 超限后 GET /announcements） | 200 | 200 | ✅ |
| read 组（GET /salaries） | 60 次配额（含前置 1 次占用） | 第 60 次 429 | ✅ |
| write 组（POST /ai-service/switch） | 第 11 次起 429 | 第 11 次 | ✅ |

> 注：read 组首次 429 出现在第 60 次调用，因独立性用例中的 `GET /announcements` 已占用 1 次 read 配额，属预期行为。

### 5.2 功能冒烟回归（[verify_rate_smoke.py](file:///D:/dify/docker/verify_rate_smoke.py)）

| 步骤 | 操作 | 结果 |
|------|------|------|
| 1 | employee 登录 | 200 ✅ |
| 2 | 工资查询 | 200 ✅ |
| 3 | 公告列表 | 200 ✅ |
| 4 | AI 对话（报销流程） | 200 ✅ |
| 5 | boss 切换至 Dify | 200 ✅ 已切换 |

### 5.3 Dify 对话链路确认

切换至 Dify 后再次对话：`HTTP 200`，`model_type=rag`（走 Dify 工作流），`consume_time=8140ms`，返回完整加班费标准表格回答。B1 改动未影响 AI 对话链路。

## 六、遗留数据处理

- 清空 Redis 中 `rate_limit:*` 测试计数；
- 删除测试产生的 `ai_service_switch_logs` 记录（3 条）；
- 恢复 AI 服务提供商为 **Dify**（与交付前状态一致）。

## 七、注意事项

- 限流窗口为固定 60 秒；如需滑动窗口可基于现有 Lua 脚本改造（ZSET 方案）。
- 登录接口仍在白名单（不对未登录请求限流），密码爆破防护未覆盖，可作为后续安全增强（按 IP 限流）。
- 配置走默认值，未加入 `.env.example`；如需覆盖可在环境变量中配置 `RATE_LIMIT_*`。

## 八、相关文件

- 验证脚本：`D:\dify\docker\verify_rate_limit.py`、`D:\dify\docker\verify_rate_smoke.py`
- 后端代码：`backend/app/middlewares/rate_limit_middleware.py`、`backend/app/services/rate_limiter.py`、`backend/app/core/config.py`
