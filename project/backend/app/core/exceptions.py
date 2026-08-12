"""业务异常与错误码定义

所有业务异常继承 BizException，全局异常处理器统一捕获并转换为标准响应。
"""
from enum import IntEnum


class ErrorCode(IntEnum):
    """业务错误码枚举"""

    # 通用错误 1xxx
    UNKNOWN_ERROR = 1000
    PARAM_INVALID = 1001
    VALIDATION_ERROR = 1002  # 请求体/参数校验失败（对应 HTTP 422）
    RESOURCE_NOT_FOUND = 1004

    # 鉴权错误 2xxx
    UNAUTHORIZED = 2001
    TOKEN_INVALID = 2002
    TOKEN_EXPIRED = 2003

    # 权限错误 3xxx
    FORBIDDEN = 3001
    PERMISSION_DENIED = 3002

    # 限流错误 4xxx
    RATE_LIMITED = 4001

    # AI 服务错误 5xxx
    MODEL_TIMEOUT = 5001
    MODEL_ERROR = 5002
    MODEL_CIRCUIT_OPEN = 5003
    RAG_NO_CONTEXT = 5004

    # 数据安全错误 6xxx
    SQL_INJECTION_DETECTED = 6001
    PROMPT_INJECTION_DETECTED = 6002


class BizException(Exception):
    """业务异常基类"""

    def __init__(self, code: ErrorCode, message: str = "") -> None:
        self.code = code
        self.message = message or code.name
        super().__init__(self.message)


class UnauthorizedError(BizException):
    def __init__(self, message: str = "未登录或登录已过期") -> None:
        super().__init__(ErrorCode.UNAUTHORIZED, message)


class ForbiddenError(BizException):
    def __init__(self, message: str = "权限不足") -> None:
        super().__init__(ErrorCode.FORBIDDEN, message)


class NotFoundError(BizException):
    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(ErrorCode.RESOURCE_NOT_FOUND, message)


class RateLimitedError(BizException):
    def __init__(self, message: str = "请求过于频繁，请稍后再试") -> None:
        super().__init__(ErrorCode.RATE_LIMITED, message)
