# E1 端到端脚本整合 + E2 测试数据清理交付

## 一、概述

| 项目 | 内容 |
|------|------|
| 任务 | E1：`test_e2e.py` 纳入测试套件，端到端回归可通过测试命令一键执行；E2：测试遗留数据清理策略与脚本 |
| 完成时间 | 2026-08-11 |
| 涉及文件 | `backend/tests/test_e2e_router.py`（新增）、`backend/pyproject.toml`、`backend/scripts/cleanup_test_data.py`（新增）、根目录 `test_e2e.py`（已删除）、`docs/06-test-strategy.md` |
| 验证环境 | Docker 容器（company-backend 镜像已重建，含新文件） |

## 二、E1 端到端脚本整合

### 2.1 问题

原根目录 [test_e2e.py](../../project/test_e2e.py)（已删除）为独立脚本：
- 非 pytest 用例，无法被 `pytest tests/` 收集；
- 只有打印无断言，无 PASS/FAIL 计数与退出码，无法接入 CI。

### 2.2 解决方案

| 变更 | 说明 |
|------|------|
| 迁移为 pytest 用例 | 新建 [test_e2e_router.py](../backend/tests/test_e2e_router.py)：8 个参数化用例（`@pytest.mark.parametrize`），对每个问题断言 `model_type` 符合预期（知识库问题走 `rag`、非知识库走 `cloud`），会话级登录 fixture 复用一次登录；`pytestmark = pytest.mark.e2e` |
| 注册 marker 并默认排除 | [pyproject.toml](../backend/pyproject.toml) 新增 `markers` 声明与 `addopts = "-v --tb=short -m 'not e2e'"`：全量单测默认排除 e2e（不依赖外部服务），显式 `-m e2e` 覆盖默认值一键执行 |
| 删除旧脚本 | 根目录 `test_e2e.py` 已删除（功能被 pytest 版本替代，无其他引用） |

### 2.3 执行方式

```bash
# 全量单元测试（默认排除 e2e，不依赖真实服务）
docker exec company-backend pytest tests/ -q
# → 97 passed, 8 deselected

# 端到端回归（AI 对话路由，需 docker compose 服务运行）
docker exec company-backend pytest tests/test_e2e_router.py -m e2e -v
# → 8 passed
```

### 2.4 验证结果

```
全量单测：97 passed, 8 deselected（e2e 默认排除，单元测试不依赖外部环境）
e2e 路由：8 passed in 31.15s（8 个问题全部按 auto 路由命中 rag/cloud）
```

## 三、E2 测试遗留数据清理

### 3.1 问题

历史回归测试（C2/C3/C4 的 `e2e_api_test.ps1`、AI 路由 e2e、早期 UI 交互测试）在真实库中遗留：
- `announcements`：`E2E-*` 前缀公告、`UI测试公告-*`；
- `salaries`：`2099+` 年份工资（e2e 用未来年份规避唯一键冲突）；
- `ai_service_switch_logs`：多次测试累积的切换历史；
- `operation_logs`：与被删目标关联的审计日志；
- Redis：`chat:session/summary/rounds:*` 测试会话记忆。

缺少统一清理手段，长期累积污染真实数据与切换历史统计。

### 3.2 解决方案

新增 [cleanup_test_data.py](../backend/scripts/cleanup_test_data.py)，约定测试特征标记并一键清理：

| 清理目标 | 特征匹配 | 说明 |
|----------|----------|------|
| announcements | `title LIKE 'E2E-%'` | e2e 脚本统一命名前缀 |
| salaries | `salary_month >= '2099-01'` | e2e 使用 2099+ 年份 |
| operation_logs | `target_table + target_id IN 被删集合` | 仅清理与被删目标关联的审计，不误伤其他 |
| ai_service_switch_logs | `--all-switch-logs` 显式全清 | 本项目切换历史均为测试/演示产生 |
| Redis 会话记忆 | `chat:session/summary/rounds:test-*` | e2e 固定 `test-` 前缀 session |

```bash
# 预览待清理数据（不删除）
docker exec company-backend python scripts/cleanup_test_data.py --dry-run
# 执行清理
docker exec company-backend python scripts/cleanup_test_data.py
# 连同全部切换历史一并清理
docker exec company-backend python scripts/cleanup_test_data.py --all-switch-logs
```

### 3.3 验证结果

实际执行清理（含 `--all-switch-logs`）：

```
announcements          5 条（E2E- 前缀）
salaries               3 条（2099+ 年份）
operation_logs         8 条（关联审计）
ai_service_switch_logs 40 条（全清）
redis 测试会话         3 个键
```

后续核对：
- 再次 `--dry-run` → **没有发现测试遗留数据，无需清理**；
- 种子数据完好：3 条种子公告、11 条工资记录保留；
- 额外清理早期 UI 交互测试遗留的 `UI测试公告-1786413765`（id=11）及其审计日志；
- `operation_logs` 保留 337 条非关联审计记录。

## 四、相关文档更新

- [06 - 测试方案](06-test-strategy.md)：第四节补充 `test_e2e_router.py` 与执行命令、第五节补充清理脚本用法与清理范围；
- [任务清单](../../准备工作/项目剩余任务与交付物清单.md)：E1/E2 标记 ✅ 完成，执行顺序第 11 项同步。

## 五、相关文档

- [13 - 测试补全记录](13-tests-completion.md) / [15 - 模块测试报告](15-c2c3c4-test-report.md)：既有测试体系
- [19 - C5/D2/D3 交付](19-c5-d2-d3-delivery.md)：前端测试基建与文档补全
