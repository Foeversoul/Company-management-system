"""Prometheus HTTP 指标采集 + 访问日志中间件

测量每个 HTTP 请求的耗时与结果，写入 Prometheus 指标：
- 计数：method + 路由模板 + status
- 耗时：method + 路由模板

同时以 INFO 级别记录访问日志（method/path/status/耗时/用户/请求ID），
实现"性能指标 + 用户行为"的可追溯。路由模板取自请求匹配后的 route.path，
动态 ID 段会保留占位符（如 /api/v1/salaries/{salary_id}），避免真实 ID 造成标签基数膨胀。
指标端点自身与文档端点不参与统计与访问日志。
"""
import time

from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.metrics import http_request_duration_seconds, http_requests_total

# 不参与统计的路径（避免循环采集）
EXCLUDE_PATHS = ("/api/v1/metrics", "/docs", "/redoc", "/openapi.json")


def _route_path(request: Request) -> str:
    """获取请求匹配的路由模板路径，未匹配时降级为路径前两段"""
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if route_path:
        return route_path
    parts = request.url.path.strip("/").split("/")
    return "/" + "/".join(parts[:2]) if parts else "/"


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start

        path = request.url.path
        if path in EXCLUDE_PATHS:
            return response

        label_path = _route_path(request)
        method = request.method
        status = str(response.status_code)
        http_requests_total.labels(method=method, path=label_path, status=status).inc()
        http_request_duration_seconds.labels(method=method, path=label_path).observe(duration)

        # 访问日志（INFO 级别，含用户标识与请求ID，用于行为追溯与性能分析）
        # 注：返回外层后 contextualize 已失效，故显式 bind request.state 中的标识
        user = getattr(request.state, "user", None)
        user_id = getattr(user, "user_id", None)
        request_id = getattr(request.state, "request_id", None)
        logger.bind(user_id=user_id, request_id=request_id).info(
            "{} {} {} {:.0f}ms", method, path, status, duration * 1000
        )
        return response
