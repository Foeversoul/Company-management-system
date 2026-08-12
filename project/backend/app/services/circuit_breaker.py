"""熔断器

云端 API 连续 3 次超时/报错，自动触发熔断 5 分钟，
期间直接返回缓存结果或兜底回复，避免用户长时间等待。
"""
import time
from functools import wraps
from typing import Any, Awaitable, Callable

from loguru import logger

from app.core.config import settings
from app.core.exceptions import BizException, ErrorCode

# 熔断状态：closed（正常）/ open（熔断中）
_state: dict[str, Any] = {
    "failure_count": 0,
    "is_open": False,
    "opened_at": 0.0,
}


def _is_still_open() -> bool:
    """判断是否仍在熔断期"""
    if not _state["is_open"]:
        return False
    elapsed = time.time() - _state["opened_at"]
    if elapsed >= settings.CIRCUIT_BREAKER_RECOVERY_TIMEOUT:
        # 熔断恢复，重置状态
        logger.info("熔断器恢复，重新放行请求")
        _state["is_open"] = False
        _state["failure_count"] = 0
        return False
    return True


def _record_failure() -> None:
    """记录一次失败，达到阈值则熔断"""
    _state["failure_count"] += 1
    if _state["failure_count"] >= settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD:
        _state["is_open"] = True
        _state["opened_at"] = time.time()
        logger.warning(
            "云端 API 连续失败 {} 次，触发熔断 {} 秒",
            _state["failure_count"],
            settings.CIRCUIT_BREAKER_RECOVERY_TIMEOUT,
        )


def _record_success() -> None:
    """记录一次成功，重置失败计数"""
    if _state["failure_count"] > 0:
        _state["failure_count"] = 0


def circuit_breaker(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """熔断器装饰器，应用于云端 API 调用函数"""

    @wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        if _is_still_open():
            raise BizException(
                ErrorCode.MODEL_CIRCUIT_OPEN,
                f"云端服务熔断中，请 {settings.CIRCUIT_BREAKER_RECOVERY_TIMEOUT} 秒后重试",
            )
        try:
            result = await func(*args, **kwargs)
            _record_success()
            return result
        except BizException:
            # 业务异常（超时/错误）记录失败
            _record_failure()
            raise
        except Exception as e:
            _record_failure()
            raise

    return wrapper


# ========== 公开接口（供 async generator 等无法使用装饰器的场景手动调用）==========
def is_open() -> bool:
    """熔断器是否处于开启（熔断）状态"""
    return _is_still_open()


def record_failure() -> None:
    """手动记录一次失败"""
    _record_failure()


def record_success() -> None:
    """手动记录一次成功"""
    _record_success()


def get_state() -> dict[str, Any]:
    """获取当前熔断器状态（监控用）"""
    return {
        "is_open": _is_still_open(),
        "failure_count": _state["failure_count"],
        "failure_threshold": settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    }
