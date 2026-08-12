"""加密/解密工具"""
import base64
import hashlib


def md5_hash(text: str) -> str:
    """MD5 哈希（仅用于缓存 key 等非安全场景）"""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def base64_encode(text: str) -> str:
    """Base64 编码"""
    return base64.b64encode(text.encode("utf-8")).decode("utf-8")


def base64_decode(text: str) -> str:
    """Base64 解码"""
    return base64.b64decode(text.encode("utf-8")).decode("utf-8")
