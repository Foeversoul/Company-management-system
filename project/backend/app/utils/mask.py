"""敏感数据脱敏工具

工资明细等敏感数据在前端展示、日志输出时自动脱敏。
"""
import re


def mask_name(name: str) -> str:
    """姓名脱敏：张三 → 张*，王小明 → 王*明"""
    if not name or len(name) == 1:
        return name
    if len(name) == 2:
        return name[0] + "*"
    return name[0] + "*" * (len(name) - 2) + name[-1]


def mask_phone(phone: str) -> str:
    """手机号脱敏：13812345678 → 138****5678"""
    if not phone or len(phone) < 7:
        return phone
    return phone[:3] + "****" + phone[-4:]


def mask_salary(amount) -> str:
    """工资金额脱敏：显示为 ****"""
    return "****"


def mask_id_card(id_card: str) -> str:
    """身份证脱敏：前 6 后 4，中间用 *"""
    if not id_card or len(id_card) < 10:
        return id_card
    return id_card[:6] + "*" * (len(id_card) - 10) + id_card[-4:]


def mask_content_by_role(content: str, role_code: str, sensitive_fields: list[str] | None = None) -> str:
    """按角色脱敏内容中的敏感字段

    Args:
        content: 原始内容
        role_code: 当前用户角色
        sensitive_fields: 需脱敏的字段名列表

    Returns:
        脱敏后的内容（boss 角色不脱敏）
    """
    if role_code == "boss":
        return content  # boss 可见完整数据
    fields = sensitive_fields or ["salary", "工资", "薪资", "password", "密码"]
    masked = content
    for field in fields:
        masked = re.sub(rf"{field}[：:]\s*[\d.]+", f"{field}: ****", masked, flags=re.IGNORECASE)
    return masked
