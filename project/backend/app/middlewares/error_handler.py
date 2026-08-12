"""全局异常处理中间件

统一捕获 BizException、请求体验证错误与未知异常，转换为标准响应格式。
所有响应均使用 UTF8JSONResponse，确保 Content-Type 包含 charset=utf-8，
避免中文错误消息在客户端出现乱码。
"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from loguru import logger
from pydantic import ValidationError as PydanticValidationError

from app.core.exceptions import BizException, ErrorCode
from app.core.response import UTF8JSONResponse


async def biz_exception_handler(request: Request, exc: BizException) -> UTF8JSONResponse:
    """业务异常处理"""
    http_status = 400
    # Token 过期/无效/未认证统一返回 401，便于前端触发重新登录
    if exc.code in (ErrorCode.UNAUTHORIZED, ErrorCode.TOKEN_INVALID, ErrorCode.TOKEN_EXPIRED):
        http_status = 401
    elif exc.code == ErrorCode.FORBIDDEN or exc.code == ErrorCode.PERMISSION_DENIED:
        http_status = 403
    elif exc.code == ErrorCode.RESOURCE_NOT_FOUND:
        http_status = 404
    elif exc.code == ErrorCode.RATE_LIMITED:
        http_status = 429
    return UTF8JSONResponse(
        status_code=http_status,
        content={"code": int(exc.code), "message": exc.message, "data": None},
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> UTF8JSONResponse:
    """请求体验证错误处理（422），使用 UTF8JSONResponse 确保 charset=utf-8"""
    # 提取第一条错误信息作为用户可见提示，避免暴露过多内部细节
    errors = exc.errors()
    first_msg = errors[0].get("msg", "请求参数校验失败") if errors else "请求参数校验失败"
    return UTF8JSONResponse(
        status_code=422,
        content={
            "code": int(ErrorCode.VALIDATION_ERROR),
            "message": first_msg,
            "data": None,
        },
    )


async def pydantic_validation_handler(
    request: Request, exc: PydanticValidationError
) -> UTF8JSONResponse:
    """Pydantic model_validator 校验错误处理（422）

    Depends() 绑定的 Pydantic model 中 model_validator 抛出的 ValueError
    会被 Pydantic 转为 ValidationError，而非 FastAPI 的 RequestValidationError，
    需单独注册处理器避免返回 500。
    """
    errors = exc.errors()
    first_msg = errors[0].get("msg", "请求参数校验失败") if errors else "请求参数校验失败"
    return UTF8JSONResponse(
        status_code=422,
        content={
            "code": int(ErrorCode.VALIDATION_ERROR),
            "message": first_msg,
            "data": None,
        },
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> UTF8JSONResponse:
    """未知异常兜底处理"""
    logger.exception("未处理的异常: {} {}", request.url.path, exc)
    return UTF8JSONResponse(
        status_code=500,
        content={"code": int(ErrorCode.UNKNOWN_ERROR), "message": "服务器内部错误", "data": None},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器"""
    app.add_exception_handler(BizException, biz_exception_handler)
    # 覆盖 FastAPI 默认的 422 响应，确保 charset=utf-8
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    # Depends() 中 Pydantic model_validator 抛出的 ValidationError（区别于 RequestValidationError）
    app.add_exception_handler(PydanticValidationError, pydantic_validation_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
