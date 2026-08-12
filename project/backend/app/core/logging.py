"""日志配置模块

基于 Loguru 实现统一日志体系：
1. **统一格式**：时间戳 | 级别 | 模块:函数:行号 | request_id | user_id | 消息，
   request_id / user_id 由中间件通过 logger.contextualize 注入（无上下文时为 "-"）
2. **分级存储**：按级别拆分文件，重要日志（ERROR/CRITICAL）保留更久
   - app_{date}.log    ：LOG_LEVEL 起，保留 30 天（日常全量）
   - warning_{date}.log：WARNING 起，保留 60 天（告警）
   - error_{date}.log  ：ERROR/CRITICAL，保留 90 天（错误/致命，长期保存）
3. **隐私脱敏**：统一 filter 对消息中的密码/密钥/Bearer Token 等敏感信息脱敏，
   防止凭据与 Token 写入日志文件与数据库
4. **异步落库**：可选传入 db_sink（AsyncLogWriter.sink），将 LOG_DB_LEVEL 及以上
   级别异步写入 MySQL（队列 + 批量），供查询分析，不阻塞业务事件循环
"""
import re
import sys
from pathlib import Path
from typing import Callable

from loguru import logger

from app.core.config import settings

# ===== 敏感信息脱敏规则（正则：保留前缀与分隔符，将值替换为 ***） =====
_SENSITIVE_PATTERNS: list[tuple[re.Pattern, str]] = [
    # 密码/密钥/API Key：password=xxx、secret: xxx、api_key=xxx（保留原分隔符 = / :）
    (re.compile(r"(?i)(password|passwd|pwd|secret|api[_-]?key|token)(\s*[=:]\s*)[\w.\-+/=]{4,}"),
     lambda m: m.group(1) + m.group(2) + "***"),
    # Bearer Token 头
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]+"), lambda m: m.group(1) + "***"),
    # JWT 格式 Token（eyJ...）
    (re.compile(r"\b(eyJ[A-Za-z0-9._\-]{10,})\.([A-Za-z0-9._\-]{4,})\.([A-Za-z0-9._\-]{4,})"),
     lambda m: "***.***.***"),
]

# 默认 extra 值：contextualize 未绑定时占位，保证格式稳定
DEFAULT_EXTRA = {"request_id": "-", "user_id": "-"}


def _sanitize_record(record) -> bool:
    """Loguru filter：补充默认 extra 并对消息做敏感信息脱敏（返回 True 表示保留）"""
    extra = record["extra"]
    for key, default in DEFAULT_EXTRA.items():
        if key not in extra:
            extra[key] = default
    msg = record["message"]
    if msg:
        for pattern, repl in _SENSITIVE_PATTERNS:
            msg = pattern.sub(repl, msg)
        record["message"] = msg
    return True


def _make_format() -> str:
    """统一日志格式：时间戳 | 级别 | 模块:函数:行号 | request_id | user_id | 消息"""
    return (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "rid=<magenta>{extra[request_id]}</magenta> uid=<magenta>{extra[user_id]}</magenta> | "
        "{message}"
    )


def setup_logging(db_sink: Callable | None = None, db_level: str | None = None) -> None:
    """初始化日志配置，应在应用启动时调用一次

    Args:
        db_sink: 异步落库 sink 回调（AsyncLogWriter.sink），为 None 时跳过落库
        db_level: 落库最低级别（默认取 settings.LOG_DB_LEVEL）
    """
    logger.remove()  # 清除默认配置

    log_dir = Path(settings.LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)

    fmt = _make_format()
    level = settings.LOG_LEVEL

    # 控制台输出（调试信息含堆栈细节）
    logger.add(
        sys.stderr,
        format=fmt,
        level=level,
        colorize=True,
        filter=_sanitize_record,
        backtrace=True,
        diagnose=settings.BACKEND_DEBUG,
    )

    # 文件输出 1：日常全量日志，保留 30 天
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        format=fmt,
        level=level,
        rotation="00:00",  # 每天午夜轮转
        retention="30 days",
        compression="zip",
        encoding="utf-8",
        filter=_sanitize_record,
        backtrace=True,
        diagnose=settings.BACKEND_DEBUG,
    )

    # 文件输出 2：告警日志（WARNING 起），保留 60 天
    logger.add(
        log_dir / "warning_{time:YYYY-MM-DD}.log",
        format=fmt,
        level="WARNING",
        rotation="00:00",
        retention=f"{settings.LOG_WARNING_RETENTION_DAYS} days",
        compression="zip",
        encoding="utf-8",
        filter=_sanitize_record,
    )

    # 文件输出 3：错误/致命日志（ERROR/CRITICAL），保留 90 天（重要日志长期保存）
    logger.add(
        log_dir / "error_{time:YYYY-MM-DD}.log",
        format=fmt,
        level="ERROR",
        rotation="00:00",
        retention=f"{settings.LOG_ERROR_RETENTION_DAYS} days",
        compression="zip",
        encoding="utf-8",
        filter=_sanitize_record,
        backtrace=True,
    )

    # 数据库落库：WARNING+ 结构化存储（队列批量写入，供查询分析）
    if db_sink is not None:
        logger.add(
            db_sink,
            level=db_level or settings.LOG_DB_LEVEL,
            filter=_sanitize_record,
            backtrace=True,
            diagnose=settings.BACKEND_DEBUG,
        )

    logger.info("日志系统初始化完成，级别：{}，落库级别：{}",
                settings.LOG_LEVEL, db_level or settings.LOG_DB_LEVEL)
