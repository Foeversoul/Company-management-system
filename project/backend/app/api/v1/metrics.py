"""Prometheus 指标端点

对外暴露 Prometheus 文本格式指标，供监控系统抓取（无需认证）。
指标内容包含 HTTP 请求统计、熔断器状态、AI 服务活跃提供商。
"""
from fastapi import APIRouter
from fastapi.responses import Response

from app.core.metrics import CONTENT_TYPE_LATEST, refresh_state_gauges, render_metrics

router = APIRouter(tags=["metrics"])


@router.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """输出 Prometheus 指标（抓取前先刷新状态类 Gauge）"""
    await refresh_state_gauges()
    return Response(content=render_metrics(), media_type=CONTENT_TYPE_LATEST)
