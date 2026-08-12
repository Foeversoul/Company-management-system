"""RBAC 权限测试

覆盖 require_permission / require_role 依赖工厂的权限校验逻辑：
- require_permission：实时 DB 校验（boss 放行；其他角色按授权权限码判断）
- require_role：精确角色控制
"""
from unittest.mock import AsyncMock, patch

import pytest

from app.api.deps import require_permission, require_role
from app.core.exceptions import ForbiddenError


def _patch_role_auth(codes: list[str]):
    """Mock 角色权限快照（codes），隔离 DB/Redis 依赖"""
    return patch(
        "app.services.role_service.get_role_auth",
        new=AsyncMock(return_value={"codes": codes, "paths": []}),
    )


@pytest.mark.asyncio
async def test_employee_cannot_access_user_list(employee_user):
    """普通员工未授权 user:list → 拒绝（实时校验）"""
    with _patch_role_auth(["salary:list", "announcement:list", "chat:send", "chat:stream"]):
        check = require_permission("user:list")
        with pytest.raises(ForbiddenError):
            await check(employee_user, None)


@pytest.mark.asyncio
async def test_finance_can_modify_salary(finance_user):
    """财务已授权 salary:update → 放行"""
    with _patch_role_auth(["salary:list", "salary:create", "salary:update", "chat:send"]):
        check = require_permission("salary:update")
        result = await check(finance_user, None)
    assert result is finance_user


@pytest.mark.asyncio
async def test_finance_denied_when_permission_revoked(finance_user):
    """移除授权后（权限配置变更）立即拒绝，无需重新登录"""
    with _patch_role_auth(["salary:list"]):
        check = require_permission("salary:update")
        with pytest.raises(ForbiddenError):
            await check(finance_user, None)


@pytest.mark.asyncio
async def test_boss_can_access_all(boss_user):
    """Boss 自动放行全部权限"""
    for code in ("user:list", "salary:update", "salary:create", "announcement:create"):
        check = require_permission(code)
        result = await check(boss_user, None)
        assert result is boss_user


@pytest.mark.asyncio
async def test_boss_allowed_for_unknown_code(boss_user):
    """boss 超级管理员放行未知权限码"""
    check = require_permission("not:registered")
    assert await check(boss_user, None) is boss_user


@pytest.mark.asyncio
async def test_non_boss_rejected_for_unknown_code(employee_user):
    """非 boss 未授权未知权限码 → 拒绝"""
    with _patch_role_auth(["salary:list"]):
        check = require_permission("not:registered")
        with pytest.raises(ForbiddenError):
            await check(employee_user, None)


@pytest.mark.asyncio
async def test_require_role_restricts_access(boss_user, employee_user):
    """require_role 精确角色控制"""
    boss_only = require_role("boss")
    assert await boss_only(boss_user) is boss_user
    with pytest.raises(ForbiddenError):
        await boss_only(employee_user)
