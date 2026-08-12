"""JWT 工具函数"""
from datetime import datetime, timezone


def extract_token_payload(token: str) -> dict:
    """从 Bearer token 中提取 payload

    注意：内部调用 decode_access_token，会校验签名与过期，
    token 无效或过期时抛出 jwt.InvalidTokenError。
    """
    from app.core.security import decode_access_token
    return decode_access_token(token)


def is_token_expired(payload: dict) -> bool:
    """判断 token 是否过期"""
    exp = payload.get("exp", 0)
    return datetime.now(timezone.utc).timestamp() > exp
