"""系统日志查询与分析路由

仅 boss 角色可访问（日志含运行细节，属敏感运维数据）。
提供：
- GET /api/v1/logs        ：按时间/级别/模块/用户/请求ID/关键词组合筛选分页查询
- GET /api/v1/logs/stats  ：日志聚合统计（级别分布 + 按小时时间线），用于快速分析
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUserDep, DbSession, require_role
from app.core.response import success
from app.services import log_service

router = APIRouter(
    prefix="/logs",
    tags=["系统日志"],
    dependencies=[Depends(require_role("boss"))],  # 仅 boss 可查询分析
)

# 日志级别白名单（与需求一致：DEBUG/INFO/WARNING/ERROR/CRITICAL）
LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@router.get("", response_model=dict)
async def list_logs(
    db: DbSession,
    user: CurrentUserDep,
    level: str | None = Query(None, pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$",
                               description="日志级别精确筛选"),
    module: str | None = Query(None, max_length=64, description="模块名称（模糊匹配）"),
    keyword: str | None = Query(None, max_length=64, description="关键词（匹配消息/堆栈/函数）"),
    user_id: int | None = Query(None, ge=1, description="用户标识"),
    request_id: str | None = Query(None, max_length=64, description="请求标识 X-Request-ID"),
    start_time: datetime | None = Query(None, description="开始时间"),
    end_time: datetime | None = Query(None, description="结束时间"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """分页查询系统日志，支持时间/级别/模块/用户/请求ID/关键词组合筛选"""
    page_result = await log_service.list_system_logs(
        db,
        level=level, module=module, keyword=keyword,
        user_id=user_id, request_id=request_id,
        start_time=start_time, end_time=end_time,
        page=page, page_size=page_size,
    )
    return success(page_result)


@router.get("/stats", response_model=dict)
async def log_stats(
    db: DbSession,
    user: CurrentUserDep,
    start_time: datetime | None = Query(None, description="开始时间"),
    end_time: datetime | None = Query(None, description="结束时间"),
    module: str | None = Query(None, max_length=64, description="模块名称（模糊匹配）"),
):
    """日志聚合统计：按级别分布 + 按小时时间线（快速定位错误集中时段）"""
    stats = await log_service.get_log_stats(
        db, start_time=start_time, end_time=end_time, module=module
    )
    return success(stats)
