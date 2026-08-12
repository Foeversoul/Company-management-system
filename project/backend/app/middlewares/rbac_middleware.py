"""RBAC 路由级权限中间件

校验当前用户角色是否拥有访问该路由的权限。

- boss：自动放行（超级管理员）
- 其他角色：实时查询该角色在 role_permissions 中授权的接口路径（Redis 缓存 + DB 兜底），
  请求路径前缀匹配任一授权路径则放行；同时保留少数"登录即可访问"的基础路径
  （个人中心 /auth/me、登出 /auth/logout、AI 服务状态 /ai-service）。
  权限配置变更后缓存立即失效，因此无需用户重新登录即可生效。

拒绝访问时写入权限检查审计日志（result=failed + 拒绝原因）。
"""
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.database import AsyncSessionLocal
from app.core.exceptions import ErrorCode
from app.core.response import UTF8JSONResponse
from app.dao.operation_log_dao import operation_log_dao

# 所有登录用户均可访问的基础路径（与业务功能权限无关）
COMMON_PATHS = ("/api/v1/auth/me", "/api/v1/auth/logout", "/api/v1/ai-service")


class RBACMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        # 公开路径放行（登录/健康检查/文档，Auth 中间件同样跳过）
        if any(path.startswith(p) for p in ("/api/v1/auth/login", "/api/v1/health", "/docs")):
            return await call_next(request)

        user = getattr(request.state, "user", None)
        if user is None:
            return await call_next(request)

        # boss 超级管理员全量放行
        if user.role_code == "boss":
            return await call_next(request)

        # 登录即可访问的基础路径
        if any(path.startswith(p) for p in COMMON_PATHS):
            return await call_next(request)

        allowed_prefixes = await self._get_allowed_prefixes(user.role_id)
        if not any(path.startswith(p) for p in allowed_prefixes):
            message = f"角色 {user.role_code} 无权访问 {path}"
            await self._record_denied(request, user, message)
            return UTF8JSONResponse(
                status_code=403,
                content={"code": int(ErrorCode.FORBIDDEN),
                         "message": message, "data": None},
            )

        return await call_next(request)

    @staticmethod
    async def _get_allowed_prefixes(role_id: int) -> set[str]:
        """实时读取角色授权接口路径的静态前缀集合（Redis 缓存 + DB 兜底）

        route_path 可能含路径参数（如 /api/v1/salaries/{salary_id}），
        取 `{` 之前的静态部分作为匹配前缀，实现请求路径前缀匹配。
        """
        from app.services.role_service import get_role_auth

        async with AsyncSessionLocal() as db:
            snapshot = await get_role_auth(db, role_id)
        return {p.split("{")[0].rstrip("/") for p in snapshot["paths"] if p}

    @staticmethod
    async def _record_denied(request: Request, user, message: str) -> None:
        """写入权限检查审计（result=failed），独立会话提交，失败不影响主流程"""
        async with AsyncSessionLocal() as db:
            try:
                await operation_log_dao.create_log(
                    db,
                    user_id=user.user_id,
                    user_name=user.real_name,
                    operation_type="check",
                    target_table="role",
                    module="role",
                    result="failed",
                    error_message=message,
                    detail="权限校验被拒绝（RBAC 路径授权）",
                    ip_address=request.client.host if request.client else None,
                )
                await db.commit()
            except Exception as e:
                logger.warning("权限检查审计写入失败: {}", e)
