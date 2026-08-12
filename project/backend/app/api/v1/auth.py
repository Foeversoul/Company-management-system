"""认证路由"""
from fastapi import APIRouter, Depends

from app.api.deps import DbSession, CurrentUserDep, get_token
from app.core.response import success
from app.schemas.auth import LoginRequest, LoginResponse, LogoutResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=dict)
async def login(req: LoginRequest, db: DbSession):
    """用户登录"""
    result = await auth_service.login(db, req.username, req.password)
    return success(result, "登录成功")


@router.post("/logout", response_model=dict)
async def logout(token: str = Depends(get_token)):
    """退出登录"""
    await auth_service.logout(token)
    return success(None, "已退出登录")


@router.get("/me", response_model=dict)
async def get_current_user_info(user: CurrentUserDep, db: DbSession):
    """获取当前用户信息（权限实时从角色授权表读取）

    前端在路由切换时静默调用本接口刷新权限缓存，
    实现角色权限配置变更后无需用户重新登录即可生效。
    """
    result = await auth_service.get_current_user_profile(db, user.user_id)
    return success(result)
