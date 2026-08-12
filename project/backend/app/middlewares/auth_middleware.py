"""认证中间件

解析 Bearer Token，校验黑名单，将用户上下文注入 request.state。
白名单路径（登录、健康检查、文档）跳过认证。
认证通过后将 user_id 绑定到日志上下文，业务层日志自动携带用户标识。
"""
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.exceptions import ErrorCode
from app.core.response import UTF8JSONResponse
from app.services.auth_service import get_current_user_from_token, is_token_blacklisted

# 无需认证的路径前缀
# /api/v1/metrics：Prometheus 抓取端点，无敏感数据，跳过认证
PUBLIC_PATHS = ("/api/v1/auth/login", "/api/v1/health", "/api/v1/metrics", "/docs", "/openapi.json", "/redoc")


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        # 公开路径放行
        if any(path.startswith(p) for p in PUBLIC_PATHS):
            return await call_next(request)

        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return UTF8JSONResponse(
                status_code=401,
                content={"code": int(ErrorCode.UNAUTHORIZED), "message": "未提供认证信息", "data": None},
            )

        token = auth[7:]
        if await is_token_blacklisted(token):
            return UTF8JSONResponse(
                status_code=401,
                content={"code": int(ErrorCode.TOKEN_INVALID), "message": "Token 已失效", "data": None},
            )

        try:
            user = await get_current_user_from_token(token)
            request.state.user = user
        except Exception:
            return UTF8JSONResponse(
                status_code=401,
                content={"code": int(ErrorCode.TOKEN_INVALID), "message": "Token 无效", "data": None},
            )

        # 绑定用户标识到日志上下文（内层业务日志自动携带 uid）
        with logger.contextualize(user_id=user.user_id):
            return await call_next(request)
