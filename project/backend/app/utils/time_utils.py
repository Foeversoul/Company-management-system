"""时间处理工具"""
from datetime import datetime, timezone, timedelta

# 东八区时区
CN_TZ = timezone(timedelta(hours=8))


def now_cn() -> datetime:
    """当前东八区时间"""
    return datetime.now(CN_TZ)


def to_cn_str(dt: datetime) -> str:
    """转东八区时间字符串"""
    return dt.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def parse_month(month_str: str) -> str:
    """校验并标准化月份格式 YYYY-MM"""
    try:
        datetime.strptime(month_str, "%Y-%m")
        return month_str
    except ValueError:
        raise ValueError(f"月份格式错误: {month_str}，应为 YYYY-MM")
