"""AI 服务管理路由

提供 AI 服务提供商的状态查询、一键切换与切换历史查询。
任何登录用户均可查看状态与切换（对话页内嵌切换器使用）；
切换操作带事务性回滚与完整审计，保证全局服务稳定。
"""
from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUserDep, DbSession
from app.core.response import success
from app.schemas.ai_service import SwitchProviderRequest
from app.services import ai_service

router = APIRouter(prefix="/ai-service", tags=["AI 服务管理"])


@router.get("/status")
async def get_status(db: DbSession, user: CurrentUserDep):
    """查询 AI 服务当前状态：活跃提供商 + 各提供商实时可用性"""
    return success(await ai_service.get_status(db))


@router.post("/switch")
async def switch_provider(req: SwitchProviderRequest, db: DbSession, user: CurrentUserDep):
    """一键切换 AI 服务提供商（事务性，失败自动回滚）"""
    result = await ai_service.switch_provider(db, user, req.provider)
    return success(result, result["message"])


@router.get("/switches")
async def list_switches(
    db: DbSession,
    user: CurrentUserDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    operator_id: int | None = Query(None, description="按操作人 ID 过滤（可选，用于查询个人最近使用）"),
):
    """查询 AI 服务切换历史（分页，可按操作人过滤）"""
    return success(await ai_service.list_switches(db, page, page_size, operator_id))
