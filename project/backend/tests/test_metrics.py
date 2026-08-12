"""Prometheus 监控指标单元测试

覆盖：
- 指标定义与文本渲染（Counter / Histogram / Gauge）
- 请求路径标签提取（路由模板 vs 降级规则）
- 状态类 Gauge 实时刷新（熔断器状态 / AI 活跃提供商 / Redis 异常兜底）
- /api/v1/metrics 端点返回 200 与正确 Content-Type
"""
from unittest.mock import MagicMock

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from starlette.testclient import TestClient

from app.core.metrics import (
    ai_active_provider,
    circuit_breaker_failures,
    circuit_breaker_open,
    http_request_duration_seconds,
    http_requests_total,
    refresh_state_gauges,
)
from app.middlewares.metrics_middleware import _route_path


# ========== 指标定义与渲染 ==========

class TestMetricsRender:
    def _render_isolated(self) -> str:
        """在隔离 registry 中注册并观测全部核心指标后渲染"""
        registry = CollectorRegistry()
        counter = Counter(
            "http_requests_total", "HTTP 请求总数", ["method", "path", "status"], registry=registry
        )
        histogram = Histogram(
            "http_request_duration_seconds", "HTTP 请求耗时（秒）", ["method", "path"], registry=registry
        )
        Gauge("circuit_breaker_open", "熔断器是否开启", registry=registry).set(1)
        Gauge("circuit_breaker_failures", "失败计数", registry=registry).set(0)
        Gauge("ai_active_provider", "AI 提供商编码", registry=registry).set(1)
        counter.labels(method="GET", path="/api/v1/health", status="200").inc()
        histogram.labels(method="GET", path="/api/v1/health").observe(0.1)
        return generate_latest(registry).decode()

    def test_render_contains_core_metrics(self):
        """渲染输出应包含全部核心指标名"""
        body = self._render_isolated()
        for name in (
            "http_requests_total",
            "http_request_duration_seconds_bucket",
            "circuit_breaker_open",
            "circuit_breaker_failures",
            "ai_active_provider",
        ):
            assert name in body

    def test_render_does_not_expose_labels_before_observe(self):
        """未观测的 Counter 不带标签输出（标签只在首次观测后出现）"""
        registry = CollectorRegistry()
        Counter("http_requests_total", "HTTP 请求总数", ["method", "path", "status"], registry=registry)
        body = generate_latest(registry).decode()
        assert 'http_requests_total{method="GET"' not in body


class TestHttpMetrics:
    def test_counter_increments_on_observe(self):
        """同一标签组合观测后计数递增"""
        before = http_requests_total.labels(
            method="GET", path="/api/v1/health", status="200"
        )._value.get()
        http_requests_total.labels(
            method="GET", path="/api/v1/health", status="200"
        ).inc()
        after = http_requests_total.labels(
            method="GET", path="/api/v1/health", status="200"
        )._value.get()
        assert after == before + 1

    def test_histogram_records_duration(self):
        """直方图观测后 sum 增长且各 bucket 计数更新"""
        hist = http_request_duration_seconds.labels(method="GET", path="/api/v1/salaries")
        before_sum = hist._sum.get()
        before_buckets = [b._value for b in hist._buckets]
        hist.observe(0.5)
        assert hist._sum.get() > before_sum
        after_buckets = [b._value for b in hist._buckets]
        assert after_buckets != before_buckets  # 至少一个 bucket 计数增加
        assert sum(after_buckets) == sum(before_buckets) + 1


# ========== 路由路径标签提取 ==========

class TestRoutePath:
    def test_template_path(self):
        """带路由模板时返回模板路径（动态 ID 不进入标签）"""
        request = _fake_request(route_path="/api/v1/salaries/{salary_id}")
        assert _route_path(request) == "/api/v1/salaries/{salary_id}"

    def test_fallback_two_segments(self):
        """未匹配路由时降级为路径前两段"""
        request = _fake_request(url_path="/api/v1/salaries/42")
        assert _route_path(request) == "/api/v1"

    def test_fallback_root(self):
        """根路径降级为 /"""
        request = _fake_request(url_path="/")
        assert _route_path(request) == "/"

    def test_fallback_single_segment(self):
        """单段路径降级为整段"""
        request = _fake_request(url_path="/docs")
        assert _route_path(request) == "/docs"


# ========== 状态类 Gauge 实时刷新 ==========

class TestRefreshStateGauges:
    async def test_circuit_closed(self, monkeypatch):
        """熔断关闭时 circuit_breaker_open=0"""
        monkeypatch.setattr(
            "app.services.circuit_breaker.get_state",
            lambda: {"is_open": False, "failure_count": 0, "failure_threshold": 3},
        )
        await refresh_state_gauges()
        assert circuit_breaker_open._value.get() == 0
        assert circuit_breaker_failures._value.get() == 0

    async def test_circuit_open(self, monkeypatch):
        """熔断开启时 circuit_breaker_open=1 并同步失败计数"""
        monkeypatch.setattr(
            "app.services.circuit_breaker.get_state",
            lambda: {"is_open": True, "failure_count": 3, "failure_threshold": 3},
        )
        await refresh_state_gauges()
        assert circuit_breaker_open._value.get() == 1
        assert circuit_breaker_failures._value.get() == 3

    async def test_ai_provider_codes(self, monkeypatch):
        """Redis 中各 provider 值映射为对应编码"""
        for raw, expected in (("auto", 1), ("cloud", 2), ("dify", 3), (None, 0), ("unknown", 0)):
            fake = _FakeRedisClient(raw)
            monkeypatch.setattr("app.core.redis_client.redis_client", fake)
            await refresh_state_gauges()
            assert ai_active_provider._value.get() == expected, f"provider={raw!r}"

    async def test_ai_provider_redis_error_fallback_zero(self, monkeypatch):
        """Redis 读取异常时置 0 且不抛出（保证抓取不中断）"""

        class _BrokenRedis:
            async def get(self, key):
                raise RuntimeError("connection refused")

        monkeypatch.setattr("app.core.redis_client.redis_client", _BrokenRedis())
        await refresh_state_gauges()  # 不应抛出
        assert ai_active_provider._value.get() == 0


# ========== /metrics 端点集成 ==========

class TestMetricsEndpoint:
    def test_endpoint_returns_prometheus_format(self):
        """GET /api/v1/metrics 返回 200 且 Content-Type 为 Prometheus 文本格式"""
        from app.main import app

        client = TestClient(app)
        resp = client.get("/api/v1/metrics")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/plain")
        assert "http_requests_total" in resp.text

    def test_endpoint_does_not_require_auth(self):
        """metrics 端点在认证白名单中，无 Token 也可访问"""
        from app.main import app

        client = TestClient(app)
        resp = client.get("/api/v1/metrics")
        assert resp.status_code == 200
        assert not resp.headers["content-type"].startswith("application/json")

    def test_request_after_scrape_records_metrics(self):
        """抓取 /metrics 后再次抓取，可观察到此前非排除路径的请求计数"""
        from app.main import app

        client = TestClient(app)
        client.get("/api/v1/metrics")  # 首次抓取（排除路径，不计数）
        client.get("/api/v1/health")   # 业务请求（被统计）
        body = client.get("/api/v1/metrics").text
        assert 'http_requests_total{method="GET",path="/api/v1/health"' in body


# ========== 辅助 ==========

def _fake_request(route_path: str | None = None, url_path: str = "/api/v1/x"):
    """构造最小 Request 代理对象"""
    request = MagicMock()
    request.scope = {"route": MagicMock(path=route_path) if route_path else None}
    request.url.path = url_path
    return request


class _FakeRedisClient:
    """内存 Redis 客户端（仅实现 get，供 refresh_state_gauges 使用）"""

    def __init__(self, value: str | None):
        self._value = value

    async def get(self, key: str) -> str | None:
        assert key == "ai_service:active_provider"
        return self._value
