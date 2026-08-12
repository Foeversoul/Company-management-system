"""限流中间件（分级限流）

基于用户 ID + 接口分组限流，不同分组使用独立计数器，避免互相挤占：
- chat  组：AI 对话（send/stream），上限最宽松（SSE 流式仅计一次请求）
- read  组：查询类读接口（列表/详情/状态）
- write 组：写操作/管理动作（用户/公告/切换等），保持严格
登录与健康检查等接口跳过限流。
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import settings
from app.core.exceptions import ErrorCode
from app.core.response import UTF8JSONResponse
from app.services.rate_limiter import check_rate_limit

# 限流白名单路径（登录用于凭证校验需宽松，且含密码传输，不记入频率统计）
SKIP_PATHS = ("/api/v1/auth/login", "/api/v1/health", "/docs", "/openapi.json")

# AI 对话前缀：走独立的 chat 限流组（StreamingResponse 只经过中间件一次）
CHAT_PREFIX = "/api/v1/chat"


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if any(path.startswith(p) for p in SKIP_PATHS):
            return await call_next(request)

        user = getattr(request.state, "user", None)
        if user is None:
            return await call_next(request)

        scope, limit = self._resolve_rate_rule(path, request.method)
        try:
            await check_rate_limit(user.user_id, scope=scope, limit=limit)
        except Exception as exc:
            return UTF8JSONResponse(
                status_code=429,
                content={"code": int(ErrorCode.RATE_LIMITED),
                         "message": str(exc), "data": None},
            )

        return await call_next(request)

    @staticmethod
    def _resolve_rate_rule(path: str, method: str) -> tuple[str, int]:
        """按接口类型解析限流分组：chat 对话 > 读接口 > 写操作"""
        if path.startswith(CHAT_PREFIX):
            return "chat", settings.RATE_LIMIT_CHAT_PER_MINUTE
        if method == "GET":
            return "read", settings.RATE_LIMIT_READ_PER_MINUTE
        return "write", settings.RATE_LIMIT_PER_MINUTE
