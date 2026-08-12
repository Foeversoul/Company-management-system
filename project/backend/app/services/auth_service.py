"""认证服务：登录、登出、Token 刷新"""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizException, ErrorCode
from app.core.security import create_access_token, decode_access_token, verify_password
from app.core.redis_client import redis_client
from app.dao.role_dao import role_dao
from app.dao.user_dao import user_dao
from app.services.data_scope import CurrentUser


async def login(db: AsyncSession, username: str, password: str) -> dict:
    """用户登录，返回 Token 与用户信息"""
    # 去除用户名首尾空白，避免复制粘贴带入的空格导致按精确匹配查不到用户
    username = (username or "").strip()
    user = await user_dao.get_by_username(db, username)
    if user is None or not verify_password(password, user.password_hash):
        raise BizException(ErrorCode.UNAUTHORIZED, "用户名或密码错误")
    if user.status != 1:
        raise BizException(ErrorCode.FORBIDDEN, "账号已被禁用")

    role = await role_dao.get_by_id(db, user.role_id)
    permissions = await role_dao.get_permissions_by_role(db, user.role_id)

    token = create_access_token({
        "user_id": user.id,
        "role_id": user.role_id,
        "role_code": role.role_code if role else "",
        "department": user.department or "",
        "real_name": user.real_name,
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username,
        "real_name": user.real_name,
        "role_code": role.role_code if role else "",
        "role_name": role.role_name if role else "",
        "permissions": [p.permission_code for p in permissions],
    }


async def logout(token: str) -> None:
    """登出：将 Token 加入 Redis 黑名单"""
    payload = decode_access_token(token)
    jti = payload.get("jti") or payload.get("user_id")
    expire = payload.get("exp", 0) - int(datetime.now(timezone.utc).timestamp())
    if expire > 0:
        await redis_client.set(f"token:blacklist:{jti}", "1", ex=expire)


async def is_token_blacklisted(token: str) -> bool:
    """检查 Token 是否已登出（黑名单）"""
    payload = decode_access_token(token)
    jti = payload.get("jti") or payload.get("user_id")
    return bool(await redis_client.get(f"token:blacklist:{jti}"))


async def get_current_user_from_token(token: str) -> CurrentUser:
    """从 Token 解析当前用户上下文"""
    payload = decode_access_token(token)
    return CurrentUser(
        user_id=payload["user_id"],
        role_id=payload["role_id"],
        role_code=payload["role_code"],
        department=payload.get("department"),
        real_name=payload.get("real_name", ""),
    )


async def get_current_user_profile(db: AsyncSession, user_id: int) -> dict:
    """查询用户最新角色与权限（/auth/me 使用）

    权限实时从角色授权表读取（Redis 缓存 + DB 兜底），
    供前端静默刷新，实现"角色权限配置变更后无需重新登录即生效"。
    """
    from app.services.role_service import get_role_auth

    user = await user_dao.get_by_id(db, user_id)
    if user is None:
        raise BizException(ErrorCode.UNAUTHORIZED, "用户不存在")
    role = await role_dao.get_by_id(db, user.role_id)
    snapshot = await get_role_auth(db, user.role_id)
    return {
        "user_id": user.id,
        "username": user.username,
        "real_name": user.real_name,
        "department": user.department,
        "role_code": role.role_code if role else "",
        "role_name": role.role_name if role else "",
        "permissions": snapshot["codes"],
    }
