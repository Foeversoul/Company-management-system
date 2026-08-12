"""认证相关测试

覆盖登录成功、密码错误/用户不存在、登出 Token 黑名单三个核心场景。
通过 mock DAO 与 Redis 隔离数据库与缓存依赖，聚焦 auth_service 业务逻辑。
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import BizException, ErrorCode
from app.core.security import create_access_token, decode_access_token, hash_password
from app.services import auth_service


def _make_user(password_hash: str) -> SimpleNamespace:
    """构造登录用例所需的用户对象"""
    return SimpleNamespace(
        id=1,
        username="testuser",
        password_hash=password_hash,
        status=1,
        role_id=3,
        department="技术部",
        real_name="测试用户",
    )


def _make_role() -> SimpleNamespace:
    """构造角色对象（employee）"""
    return SimpleNamespace(id=3, role_code="employee", role_name="普通员工")


def _patch_login_dao(user):
    """替换 login 依赖的 DAO，返回固定用户与角色"""
    return (
        patch.object(auth_service.user_dao, "get_by_username", AsyncMock(return_value=user)),
        patch.object(auth_service.role_dao, "get_by_id", AsyncMock(return_value=_make_role())),
        patch.object(
            auth_service.role_dao,
            "get_permissions_by_role",
            AsyncMock(return_value=[]),
        ),
    )


@pytest.mark.asyncio
async def test_login_success(sample_user_payload):
    """登录成功：返回 Token 与用户信息，Token 载荷可解码"""
    user = _make_user(hash_password(sample_user_payload["password"]))
    mocks = _patch_login_dao(user)
    for m in mocks:
        m.start()
    try:
        result = await auth_service.login(None, sample_user_payload["username"], sample_user_payload["password"])
    finally:
        for m in mocks:
            m.stop()

    # 返回结构校验
    assert result["access_token"]
    assert result["token_type"] == "bearer"
    assert result["user_id"] == 1
    assert result["username"] == "testuser"
    assert result["role_code"] == "employee"
    assert result["permissions"] == []

    # Token 载荷可解码且包含正确 user_id
    payload = decode_access_token(result["access_token"])
    assert payload["user_id"] == 1
    assert payload["role_code"] == "employee"


@pytest.mark.asyncio
async def test_login_wrong_password(sample_user_payload):
    """密码错误应抛出 UNAUTHORIZED"""
    user = _make_user(hash_password(sample_user_payload["password"]))
    mocks = _patch_login_dao(user)
    for m in mocks:
        m.start()
    try:
        with pytest.raises(BizException) as exc_info:
            await auth_service.login(None, "testuser", "wrong-password")
    finally:
        for m in mocks:
            m.stop()
    assert exc_info.value.code == ErrorCode.UNAUTHORIZED


@pytest.mark.asyncio
async def test_login_unknown_user(sample_user_payload):
    """用户不存在应抛出 UNAUTHORIZED（与密码错误同一提示，避免账号枚举）"""
    mocks = _patch_login_dao(None)
    for m in mocks:
        m.start()
    try:
        with pytest.raises(BizException) as exc_info:
            await auth_service.login(None, "nobody", sample_user_payload["password"])
    finally:
        for m in mocks:
            m.stop()
    assert exc_info.value.code == ErrorCode.UNAUTHORIZED


@pytest.mark.asyncio
async def test_logout_blacklist(fake_redis, monkeypatch):
    """登出后 Token 进入黑名单，其他 Token 不受影响"""
    monkeypatch.setattr(auth_service, "redis_client", fake_redis)

    token_a = create_access_token({"user_id": 1, "role_id": 3, "role_code": "employee"})
    token_b = create_access_token({"user_id": 2, "role_id": 3, "role_code": "employee"})

    assert await auth_service.is_token_blacklisted(token_a) is False

    await auth_service.logout(token_a)

    assert await auth_service.is_token_blacklisted(token_a) is True
    assert await auth_service.is_token_blacklisted(token_b) is False
