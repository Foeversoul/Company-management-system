"""安全模块：JWT 编解码 + bcrypt 密码哈希

提供无状态鉴权所需的 Token 生成与校验、密码加密与比对。
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import uuid

import jwt
import bcrypt

from app.core.config import settings


# ========== 密码哈希 ==========
def hash_password(password: str) -> str:
    """对明文密码进行 bcrypt 哈希"""
    # bcrypt 4.x 版本使用 hashpw 方法
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """校验明文密码与哈希是否匹配"""
    # bcrypt 4.x 版本使用 checkpw 方法
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


# ========== JWT Token ==========
def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """生成 JWT access token

    Args:
        data: 载荷数据，至少包含 user_id 与 role
        expires_delta: 过期时长，默认取配置中的访问令牌有效期
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        # 唯一 Token ID，使登出黑名单按单 Token 粒度生效，避免单设备登出拉黑该用户所有 Token
        "jti": str(uuid.uuid4()),
    })
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """解码并校验 JWT token

    Raises:
        jwt.InvalidTokenError: token 无效或过期
    """
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
