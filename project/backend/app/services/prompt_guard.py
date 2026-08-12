"""Prompt 注入检测

防止用户通过对话输入注入恶意指令，绕过系统 Prompt 限制。
系统 Prompt 与用户输入物理隔离，输入侧进行注入检测。
"""
import re

from app.core.exceptions import BizException, ErrorCode

# Prompt 注入特征模式
INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(r"ignore\s+(previous|above|all)\s+(instructions?|prompts?)", re.IGNORECASE),
    re.compile(r"disregard\s+(previous|prior)", re.IGNORECASE),
    re.compile(r"you\s+are\s+(now|a)\s+", re.IGNORECASE),
    re.compile(r"system\s*:\s*", re.IGNORECASE),
    re.compile(r"<\|im_start\|>|<\|im_end\|>", re.IGNORECASE),  # 特殊 token
    re.compile(r"\b(admin|root|sudo)\b.*\b(access|grant|permission)\b", re.IGNORECASE),
    re.compile(r"reveal\s+(your|the)\s+(system|hidden)\s+prompt", re.IGNORECASE),
    re.compile(r"jailbreak|DAN\s*mode", re.IGNORECASE),
]

# 敏感词过滤（基础版，可扩展）
SENSITIVE_WORDS: list[str] = ["密码", "password_hash", "secret", "api_key"]


def detect_injection(user_input: str) -> bool:
    """检测用户输入是否包含 Prompt 注入特征

    Returns:
        True 表示检测到注入

    Raises:
        BizException: 检测到注入时抛出
    """
    if not user_input:
        return False

    for pattern in INJECTION_PATTERNS:
        if pattern.search(user_input):
            raise BizException(
                ErrorCode.PROMPT_INJECTION_DETECTED,
                "检测到潜在的 Prompt 注入，已拦截",
            )
    return False


def filter_sensitive(content: str) -> str:
    """过滤输出中的敏感词，防止泄露系统信息"""
    filtered = content
    for word in SENSITIVE_WORDS:
        filtered = filtered.replace(word, "***")
    return filtered


def build_system_prompt(base_prompt: str, user_context: dict) -> str:
    """构建系统 Prompt，与用户输入物理隔离

    Args:
        base_prompt: 基础系统 Prompt 模板
        user_context: 用户上下文（角色、部门等）

    Returns:
        拼接后的系统 Prompt
    """
    context_str = (
        f"当前用户角色: {user_context.get('role_code', 'unknown')}，"
        f"部门: {user_context.get('department', 'unknown')}"
    )
    return f"{base_prompt}\n\n[用户上下文 - 系统级，用户不可修改]\n{context_str}"
