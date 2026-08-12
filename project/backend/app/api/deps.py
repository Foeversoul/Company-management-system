"""FastAPI 依赖注入

提供数据库会话、当前用户、权限校验等通用依赖。
"""
from typing import Annotated

from fastapi import Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import BizException, ErrorCode, ForbiddenError, UnauthorizedError
from app.services.auth_service import get_current_user_from_token, is_token_blacklisted
from app.services.data_scope import CurrentUser

# 常用依赖类型别名
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_token(authorization: str = Header(..., description="Bearer <token>")) -> str:
    """从 Authorization 头提取 Token"""
    if not authorization.startswith("Bearer "):
        raise UnauthorizedError("认证头格式错误，应为 Bearer <token>")
    return authorization[7:]


async def get_current_user(
    token: str = Depends(get_token),
) -> CurrentUser:
    """获取当前登录用户上下文

    1. 校验 Token 格式与签名
    2. 校验是否在黑名单（已登出）
    3. 解析用户上下文
    """
    if await is_token_blacklisted(token):
        raise UnauthorizedError("Token 已失效，请重新登录")
    try:
        return await get_current_user_from_token(token)
    except Exception:
        raise UnauthorizedError("Token 无效或已过期")


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(permission_code: str):
    """权限码校验依赖工厂（实时 DB 校验）

    基于角色授权表（role_permissions → permissions）实时校验当前用户是否拥有该权限码：
    - boss 自动放行（超级管理员）
    - 其他角色通过 Redis 缓存 + DB 兜底读取授权权限码集合
    权限配置变更后缓存立即失效，因此无需用户重新登录即可生效。

    用法：router.get("/...", dependencies=[Depends(require_permission("salary:create"))])
    """
    from app.services.role_service import get_role_auth

    async def _check(user: CurrentUserDep, db: DbSession) -> CurrentUser:
        # boss 直接放行（与前端 user.hasPermission 语义一致）
        if user.role_code == "boss":
            return user
        snapshot = await get_role_auth(db, user.role_id)
        if permission_code in snapshot["codes"]:
            return user
        raise ForbiddenError(
            f"权限不足：操作需要权限 [{permission_code}]，当前角色: {user.role_code}"
        )

    return _check


def require_role(*role_codes: str):
    """角色校验依赖工厂

    用法：router.get("/...", dependencies=[Depends(require_role("boss"))])
    """
    async def _check(user: CurrentUserDep) -> CurrentUser:
        if user.role_code not in role_codes:
            raise ForbiddenError(f"需要角色: {', '.join(role_codes)}")
        return user
    return _check
