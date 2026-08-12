"""SQL 安全防护：白名单校验 + 参数化执行

防止 AI 生成的 SQL 片段造成注入或越权操作。
所有 AI 生成的条件均需通过本模块校验后方可执行。
"""
import re

from app.core.exceptions import BizException, ErrorCode

# 允许操作的表名白名单
ALLOWED_TABLES: frozenset[str] = frozenset({
    "users", "roles", "permissions", "role_permissions",
    "salaries", "announcements", "operation_logs", "chat_records",
})

# 允许的字段白名单（按表分组）
ALLOWED_FIELDS: dict[str, frozenset[str]] = {
    "salaries": frozenset({"id", "user_id", "salary_month", "base_pay", "bonus", "deduction", "total"}),
    "users": frozenset({"id", "username", "role_id", "real_name", "department", "status"}),
    "announcements": frozenset({"id", "title", "content", "publisher_id", "publish_time", "status"}),
}

# 危险关键词黑名单（SQL 注入特征）
DANGEROUS_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(drop|truncate|alter|create|grant|revoke)\b", re.IGNORECASE),
    re.compile(r"--", re.IGNORECASE),  # SQL 注释
    re.compile(r";\s*\w", re.IGNORECASE),  # 语句拼接
    re.compile(r"\b(union)\s+select", re.IGNORECASE),  # UNION 注入
    re.compile(r"\b(exec|execute)\b", re.IGNORECASE),
]


def validate_table(table_name: str) -> str:
    """校验表名是否在白名单内"""
    if table_name.lower() not in ALLOWED_TABLES:
        raise BizException(
            ErrorCode.SQL_INJECTION_DETECTED,
            f"非法表名: {table_name}，不在操作白名单内",
        )
    return table_name.lower()


def validate_fields(table_name: str, fields: list[str]) -> list[str]:
    """校验字段名是否在该表的白名单内"""
    allowed = ALLOWED_FIELDS.get(table_name.lower(), frozenset())
    for field in fields:
        if field.lower() not in allowed:
            raise BizException(
                ErrorCode.SQL_INJECTION_DETECTED,
                f"非法字段名: {field}，表 {table_name} 不允许操作该字段",
            )
    return [f.lower() for f in fields]


def sanitize_conditions(conditions: str) -> str:
    """清洗 AI 生成的条件 SQL 片段

    - 检测危险关键词
    - 去除首尾空白
    返回安全条件字符串（仍需通过 ORM 参数化执行，禁止直接拼接）
    """
    if not conditions:
        return ""
    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(conditions):
            raise BizException(
                ErrorCode.SQL_INJECTION_DETECTED,
                "检测到 SQL 注入特征，已拦截",
            )
    return conditions.strip()


def validate_operation(operation: dict) -> dict:
    """校验本地模型提取的完整操作参数

    Args:
        operation: 包含 target_table/operation_type/conditions 的字典

    Returns:
        校验通过的操作参数
    """
    table = validate_table(operation.get("target_table", ""))
    op_type = operation.get("operation_type", "").lower()
    if op_type not in ("select", "insert", "update", "delete"):
        raise BizException(ErrorCode.PARAM_INVALID, f"非法操作类型: {op_type}")
    conditions = sanitize_conditions(operation.get("conditions", ""))
    return {
        "target_table": table,
        "operation_type": op_type,
        "conditions": conditions,
        "role_required": operation.get("role_required"),
    }
