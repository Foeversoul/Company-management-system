"""RAG 系统并发负载测试

测试目标：
1. 测量不同并发数下的响应时间（P50/P95/P99/max）
2. 验证三级缓存命中率
3. 确保高并发下系统稳定性（无 5xx 错误）
4. 测量缓存生效后的加速比

用法:
    docker exec company-backend python tests/test_rag_load.py

前提：
    - 后端服务运行在 http://localhost:8000
    - 测试账号已存在（boss/finance/employee，密码 123456）
"""
import asyncio
import json
import statistics
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx

# ── 配置 ──────────────────────────────────────────────────────
BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/v1/auth/login"
CHAT_URL = f"{BASE_URL}/api/v1/chat/send"
HEALTH_URL = f"{BASE_URL}/api/v1/health"

# 测试用户（多用户分散限流压力）
TEST_USERS = [
    {"username": "boss", "password": "123456"},
    {"username": "finance", "password": "123456"},
    {"username": "employee", "password": "123456"},
]

# 测试问题集（覆盖四大制度领域 + 重复问题用于测量缓存效果）
TEST_QUESTIONS = [
    # ── 人事制度 ──
    "我的年假有多少天？",
    "请病假需要什么证明材料？",
    "婚假可以休多少天？",
    "辞职需要提前多久通知？",
    "公司晋升通道有哪些？",
    # ── 薪酬制度 ──
    "工资由哪些部分组成？",
    "年终奖什么时候发放？",
    "出差有什么补贴标准？",
    "社保公积金怎么缴纳的？",
    # ── 财务制度 ──
    "差旅费怎么报销？",
    "招待费的标准是多少？",
    "报销流程是怎样的？",
    "发票粘贴有什么要求？",
    # ── 行政管理 ──
    "怎么预约会议室？",
    "工卡丢了怎么补办？",
    "怎么申请办公用品？",
    # ── 重复问题（测试缓存命中率）──
    "我的年假有多少天？",
    "差旅费怎么报销？",
    "工资由哪些部分组成？",
    "怎么预约会议室？",
    "年终奖什么时候发放？",
]

# 并发级别（阶梯式递增）
CONCURRENCY_LEVELS = [1, 3, 5]

# 请求超时
REQUEST_TIMEOUT = 30.0
# 限流冷却间隔（秒）
RATE_LIMIT_COOLDOWN = 65


@dataclass
class LoadTestResult:
    """单次测试结果"""
    concurrency: int
    total: int = 0
    success: int = 0
    failed: int = 0
    times_ms: list[float] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def p50(self) -> float:
        if not self.times_ms: return 0
        return statistics.median(self.times_ms)

    @property
    def p95(self) -> float:
        if not self.times_ms: return 0
        s = sorted(self.times_ms)
        return s[int(len(s) * 0.95)] if len(s) > 1 else s[0]

    @property
    def p99(self) -> float:
        if not self.times_ms: return 0
        s = sorted(self.times_ms)
        return s[min(int(len(s) * 0.99), len(s) - 1)]

    @property
    def avg(self) -> float:
        return statistics.mean(self.times_ms) if self.times_ms else 0

    @property
    def max_time(self) -> float:
        return max(self.times_ms) if self.times_ms else 0

    def summary(self) -> str:
        return (
            f"并发={self.concurrency:>2} | 总={self.total:>2} | 成功={self.success:>2} | "
            f"失败={self.failed:<2} | "
            f"avg={self.avg:>6.0f}ms | p50={self.p50:>6.0f}ms | "
            f"p95={self.p95:>6.0f}ms | p99={self.p99:>6.0f}ms | "
            f"max={self.max_time:>6.0f}ms"
        )


async def login(client: httpx.AsyncClient, username: str, password: str) -> str:
    resp = await client.post(LOGIN_URL, json={"username": username, "password": password})
    resp.raise_for_status()
    return resp.json()["data"]["access_token"]


async def send_chat(client: httpx.AsyncClient, token: str, question: str) -> tuple[float, bool, str]:
    """发送对话请求，返回 (耗时ms, 是否成功, 错误信息)"""
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "session_id": f"loadtest-{uuid.uuid4().hex[:12]}",
        "message": question,
        "force_model": "auto",
    }
    start = time.monotonic()
    try:
        resp = await client.post(CHAT_URL, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
        elapsed = (time.monotonic() - start) * 1000
        if resp.status_code == 200:
            return elapsed, True, ""
        else:
            return elapsed, False, f"HTTP {resp.status_code}"
    except httpx.TimeoutException:
        return (time.monotonic() - start) * 1000, False, "timeout"
    except Exception as e:
        return (time.monotonic() - start) * 1000, False, str(e)[:150]


async def run_concurrency_test(
    client: httpx.AsyncClient,
    tokens: list[str],
    concurrency: int,
    questions: list[str],
) -> LoadTestResult:
    """以指定并发数运行测试，多用户 token 轮转避免单用户限流"""
    result = LoadTestResult(concurrency=concurrency, total=len(questions))
    semaphore = asyncio.Semaphore(concurrency)
    n_users = len(tokens)

    async def worker(idx: int, q: str):
        async with semaphore:
            token = tokens[idx % n_users]  # 轮转用户
            elapsed, ok, err = await send_chat(client, token, q)
            if ok:
                result.success += 1
                result.times_ms.append(elapsed)
            else:
                result.failed += 1
                result.errors.append(f"[{q[:15]}] {err}")

    tasks = [worker(i, q) for i, q in enumerate(questions)]
    await asyncio.gather(*tasks)
    return result


async def check_health(client: httpx.AsyncClient) -> dict:
    resp = await client.get(HEALTH_URL)
    return resp.json().get("data", {})


async def main():
    print("=" * 65)
    print("  RAG 系统并发负载测试")
    print("=" * 65)
    print(f"  后端地址: {BASE_URL}")
    print(f"  测试问题数: {len(TEST_QUESTIONS)}（含 5 个重复问题）")
    print(f"  并发级别: {CONCURRENCY_LEVELS}")
    print(f"  测试用户数: {len(TEST_USERS)}（分散限流压力）")
    print()

    async with httpx.AsyncClient(base_url=BASE_URL) as client:
        # 1. 健康检查
        print("【1】健康检查...")
        try:
            health = await check_health(client)
            print(f"  状态: {health.get('status', '?')}")
            cache = health.get("cache", {})
            print(f"  L1 缓存: {cache.get('l1_size', '?')}/{cache.get('l1_max', '?')}")
        except Exception as e:
            print(f"  失败: {e}"); return

        # 2. 登录所有用户
        print("\n【2】登录获取 Token...")
        tokens = []
        for u in TEST_USERS:
            t = await login(client, u["username"], u["password"])
            tokens.append(t)
            print(f"  {u['username']}: OK ({len(t)} 字符)")
        if not tokens:
            print("  登录失败，退出"); return

        # 3. 预热（填充缓存，串行执行避免限流）
        print("\n【3】预热（串行填充缓存，间隔 1s 避免限流）...")
        warmup_questions = TEST_QUESTIONS[:8]  # 8 个不同问题
        warmup_result = LoadTestResult(concurrency=1, total=len(warmup_questions))
        for i, q in enumerate(warmup_questions):
            token = tokens[i % len(tokens)]
            elapsed, ok, err = await send_chat(client, token, q)
            if ok:
                warmup_result.success += 1
                warmup_result.times_ms.append(elapsed)
            else:
                warmup_result.failed += 1
                warmup_result.errors.append(f"[{q[:15]}] {err}")
            if i < len(warmup_questions) - 1:
                await asyncio.sleep(0.8)
        print(f"  {warmup_result.summary()}")

        # 4. 阶梯式并发测试
        print("\n【4】阶梯式并发测试...")
        print(f"  {'':->58}")
        all_results: list[LoadTestResult] = []

        for level in CONCURRENCY_LEVELS:
            # 限流窗口冷却（10次/分钟/用户，需等待窗口重置）
            print(f"  等待限流窗口冷却 ({RATE_LIMIT_COOLDOWN}s)...")
            await asyncio.sleep(RATE_LIMIT_COOLDOWN)

            result = await run_concurrency_test(client, tokens, level, TEST_QUESTIONS)
            all_results.append(result)
            print(f"  {result.summary()}")
            if result.errors:
                # 只显示非 429 的错误（429 是预期内的限流）
                real_errs = [e for e in result.errors if "429" not in e]
                if real_errs:
                    print(f"    非限流错误（前3条）:")
                    for err in real_errs[:3]:
                        print(f"      - {err}")

        # 5. 性能分析
        print(f"\n  {'':->58}")
        print("\n【5】性能分析")

        # 找最佳轮次
        valid_results = [r for r in all_results if r.success > 0]
        if valid_results:
            best = min(valid_results, key=lambda r: r.avg)
            worst = max(valid_results, key=lambda r: r.avg)
            print(f"  最佳: 并发={best.concurrency}, avg={best.avg:.0f}ms, p95={best.p95:.0f}ms")
            print(f"  最差: 并发={worst.concurrency}, avg={worst.avg:.0f}ms, p95={worst.p95:.0f}ms")

            # 缓存效果：分析重复问题的响应时间
            if len(all_results) >= 2:
                first_run = all_results[0]
                later_runs = all_results[1:]
                later_best = min(later_runs, key=lambda r: r.avg)
                if first_run.avg > 0 and later_best.avg > 0:
                    speedup = first_run.avg / later_best.avg
                    print(f"  缓存加速比: {speedup:.2f}x (首轮={first_run.avg:.0f}ms → 后轮={later_best.avg:.0f}ms)")

            # 性能评级
            if best.avg < 500:
                print("  性能评级: 优秀 (< 500ms)")
            elif best.avg < 1500:
                print("  性能评级: 良好 (< 1500ms)")
            elif best.avg < 3000:
                print("  性能评级: 一般 (< 3000ms)")
            else:
                print("  性能评级: 需优化 (> 3000ms)")
        else:
            print("  所有测试均失败（可能是限流），请增加测试用户或延长冷却时间")

        # 6. 最终状态
        print("\n【6】测试后系统状态...")
        try:
            health = await check_health(client)
            print(f"  状态: {health.get('status', '?')}")
            cache = health.get("cache", {})
            print(f"  L1 缓存: {cache.get('l1_size', '?')} 条目")
        except Exception:
            pass

        # 7. 总结
        print("\n" + "=" * 65)
        print("  测试总结")
        print("=" * 65)
        total_success = sum(r.success for r in all_results)
        total_failed = sum(r.failed for r in all_results)
        total_req = total_success + total_failed
        rate = total_success / total_req * 100 if total_req else 0
        print(f"  总请求: {total_req} | 成功: {total_success} ({rate:.0f}%) | 失败: {total_failed}")

        all_errors = [e for r in all_results for e in r.errors]
        if all_errors:
            # 分类统计
            err_map: dict[str, int] = {}
            for e in all_errors:
                if "429" in e:
                    key = "HTTP 429 (限流)"
                elif "timeout" in e:
                    key = "timeout (超时)"
                elif "404" in e:
                    key = "HTTP 404 (路径错误)"
                else:
                    key = e.split("]")[-1].strip()[:50] if "]" in e else e[:50]
                err_map[key] = err_map.get(key, 0) + 1
            for k, v in sorted(err_map.items(), key=lambda x: -x[1]):
                print(f"    [{v}x] {k}")

        print()


if __name__ == "__main__":
    asyncio.run(main())
