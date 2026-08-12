"""v1 路由聚合

将所有子路由统一挂载到 /api/v1 前缀下。
"""
from fastapi import APIRouter

from app.api.v1 import (
    ai_service,
    announcements,
    audit,
    auth,
    chat,
    health,
    logs,
    metrics,
    roles,
    salaries,
    users,
)

api_router = APIRouter(prefix="/api/v1")

# 挂载各模块路由
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(salaries.router)
api_router.include_router(announcements.router)
api_router.include_router(chat.router)
api_router.include_router(audit.router)
api_router.include_router(ai_service.router)
api_router.include_router(logs.router)
api_router.include_router(metrics.router)
