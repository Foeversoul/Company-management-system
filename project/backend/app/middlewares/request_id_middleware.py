"""请求 ID 中间件

为每个请求生成唯一 X-Request-ID，贯穿日志链路，便于问题追踪。
通过 logger.contextualize 将 request_id 注入当前请求上下文，
使整条调用链（含各 Service 的日志）自动携带该标识。
"""
import uuid

from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())[:8]
        request.state.request_id = request_id

        # 绑定 request_id 到日志上下文，内层所有日志自动携带
        with logger.contextualize(request_id=request_id):
            response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
