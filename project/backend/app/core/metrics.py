"""Prometheus 监控指标模块

集中定义应用运行指标，供 /api/v1/metrics 端点输出：

- `http_requests_total`：HTTP 请求计数（method / 路由模板 / status 标签）
- `http_request_duration_seconds`：HTTP 请求耗时直方图（告警规则依赖其 bucket）
- `circuit_breaker_open` / `circuit_breaker_failures`：云端大模型熔断器状态
- `ai_active_provider`：当前活跃 AI 提供商编码（1=auto 2=cloud 3=dify 0=未知）

状态类 Gauge（熔断器 / AI 提供商）在 /metrics 请求时通过
`refresh_state_gauges()` 实时刷新，保证指标即时反映当前运行状态。
"""
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

# ---- HTTP 请求指标 ----
# path 使用路由模板（如 /api/v1/salaries/{salary_id}），避免动态 ID 造成标签基数膨胀
http_requests_total = Counter(
    "http_requests_total",
    "HTTP 请求总数",
    ["method", "path", "status"],
)
http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP 请求耗时（秒）",
    ["method", "path"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# ---- 熔断器状态 ----
circuit_breaker_open = Gauge(
    "circuit_breaker_open",
    "云端大模型熔断器是否开启（1=熔断中）",
)
circuit_breaker_failures = Gauge(
    "circuit_breaker_failures",
    "熔断器当前连续失败计数",
)

# ---- AI 服务状态 ----
# provider 编码：auto=1 cloud=2 dify=3，未知=0
ai_active_provider = Gauge(
    "ai_active_provider",
    "当前活跃 AI 提供商编码（1=auto 2=cloud 3=dify 0=未知）",
)

_PROVIDER_CODE = {"auto": 1, "cloud": 2, "dify": 3}


async def refresh_state_gauges() -> None:
    """在 /metrics 请求时实时刷新状态类指标

    熔断器状态直接从内存读取；AI 活跃提供商从 Redis 缓存读取
    （与运行时状态单一数据源保持一致），读取失败置 0 不影响抓取。
    """
    from app.services.circuit_breaker import get_state

    state = get_state()
    circuit_breaker_open.set(1 if state["is_open"] else 0)
    circuit_breaker_failures.set(state["failure_count"])

    try:
        from app.core.redis_client import redis_client

        value = await redis_client.get("ai_service:active_provider")
        ai_active_provider.set(_PROVIDER_CODE.get(value, 0))
    except Exception:
        ai_active_provider.set(0)


def render_metrics() -> bytes:
    """渲染 Prometheus 文本格式指标"""
    return generate_latest()


__all__ = [
    "http_requests_total",
    "http_request_duration_seconds",
    "circuit_breaker_open",
    "circuit_breaker_failures",
    "ai_active_provider",
    "refresh_state_gauges",
    "render_metrics",
    "CONTENT_TYPE_LATEST",
]
