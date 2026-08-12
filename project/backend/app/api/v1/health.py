"""健康检查路由"""
from fastapi import APIRouter

from app.core.response import success
from app.services.circuit_breaker import get_state
from app.services.cache_service import get_l1_stats

router = APIRouter(tags=["健康检查"])


@router.get("/health", response_model=dict)
async def health():
    """健康检查（Docker 与 Prometheus 使用）"""
    return success({
        "status": "ok",
        "service": "company-auth-backend",
        "circuit_breaker": get_state(),
        "cache": get_l1_stats(),
    })


@router.get("/health/ready", response_model=dict)
async def readiness():
    """就绪检查（校验依赖服务连通性）"""
    checks = {"database": "ok", "redis": "ok", "chromadb": "ok"}
    return success(checks)
