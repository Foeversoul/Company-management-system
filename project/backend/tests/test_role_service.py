"""角色权限管理模块测试

覆盖：
1. 角色创建：成功、编码格式、role_code/role_name 防重名
2. 角色修改：成功、防重名（排除自身）、不存在
3. 角色删除：内置角色保护、用户引用保护、成功（清理权限 + 清缓存 + 审计）
4. 权限分配：无效权限 ID 校验、缓存失效
5. 权限实时读取：缓存命中 / 缓存未命中回退 DB
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import BizException, NotFoundError
from app.services import role_service


def _role(id: int = 4, role_code: str = "hr", role_name: str = "人事", **overrides) -> SimpleNamespace:
    data = {"id": id, "role_code": role_code, "role_name": role_name, "description": None}
    data.update(overrides)
    return SimpleNamespace(**data)


@pytest.fixture(autouse=True)
def _patch_audit():
    """所有用例屏蔽审计写入"""
    with patch("app.services.role_service.audit_service.record_operation", new=AsyncMock()):
        yield


class TestCreateRole:
    @pytest.mark.asyncio
    async def test_create_success(self, boss_user):
        with patch.object(role_service.role_dao, "get_by_code", new=AsyncMock(return_value=None)), \
             patch.object(role_service.role_dao, "get_by_name", new=AsyncMock(return_value=None)), \
             patch.object(role_service.role_dao, "create", new=AsyncMock(return_value=_role())) as mock_create:
            result = await role_service.create_role(None, "hr", "人事", "人力资源", boss_user)
        assert result["role_code"] == "hr"
        assert result["role_name"] == "人事"
        assert mock_create.await_args.args[0] is None  # db 透传
        assert mock_create.await_args.args[1]["role_code"] == "hr"

    @pytest.mark.asyncio
    async def test_invalid_code_rejected(self, boss_user):
        with pytest.raises(BizException):
            await role_service.create_role(None, "HR-1", "人事", None, boss_user)
        with pytest.raises(BizException):
            await role_service.create_role(None, "1hr", "人事", None, boss_user)

    @pytest.mark.asyncio
    async def test_duplicate_code_rejected(self, boss_user):
        with patch.object(role_service.role_dao, "get_by_code", new=AsyncMock(return_value=_role(role_code="hr"))):
            with pytest.raises(BizException) as exc:
                await role_service.create_role(None, "hr", "人事", None, boss_user)
        assert "已存在" in str(exc.value.message)

    @pytest.mark.asyncio
    async def test_duplicate_name_rejected(self, boss_user):
        with patch.object(role_service.role_dao, "get_by_code", new=AsyncMock(return_value=None)), \
             patch.object(role_service.role_dao, "get_by_name", new=AsyncMock(return_value=_role(role_name="人事"))):
            with pytest.raises(BizException) as exc:
                await role_service.create_role(None, "hr", "人事", None, boss_user)
        assert "已存在" in str(exc.value.message)


class TestUpdateRole:
    @pytest.mark.asyncio
    async def test_update_success_self_name_allowed(self, boss_user):
        """修改自身名称不触发重名（排除自身）"""
        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=_role())), \
             patch.object(role_service.role_dao, "get_by_name", new=AsyncMock(return_value=_role())), \
             patch.object(role_service.role_dao, "update", new=AsyncMock(return_value=_role(role_name="人事经理"))):
            result = await role_service.update_role(None, 4, "人事经理", "新描述", boss_user)
        assert result["role_name"] == "人事经理"

    @pytest.mark.asyncio
    async def test_update_not_found(self, boss_user):
        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=None)):
            with pytest.raises(NotFoundError):
                await role_service.update_role(None, 999, "人事", None, boss_user)

    @pytest.mark.asyncio
    async def test_update_duplicate_name_rejected(self, boss_user):
        """与其它角色重名 → 拒绝"""
        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=_role(id=4))), \
             patch.object(role_service.role_dao, "get_by_name", new=AsyncMock(return_value=_role(id=5, role_name="人事"))):
            with pytest.raises(BizException) as exc:
                await role_service.update_role(None, 4, "人事", None, boss_user)
        assert "已存在" in str(exc.value.message)


class TestDeleteRole:
    @pytest.mark.asyncio
    async def test_builtin_role_rejected(self, boss_user):
        """内置角色（boss/finance/employee）不可删除"""
        for code in ("boss", "finance", "employee"):
            with patch.object(role_service.role_dao, "get_by_id",
                              new=AsyncMock(return_value=_role(role_code=code))):
                with pytest.raises(BizException) as exc:
                    await role_service.delete_role(None, 1, boss_user)
            assert "不可删除" in str(exc.value.message)

    @pytest.mark.asyncio
    async def test_role_with_users_rejected(self, boss_user):
        """角色下存在用户时不可删除"""
        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=_role())), \
             patch.object(role_service.role_dao, "count_users_by_role", new=AsyncMock(return_value=3)):
            with pytest.raises(BizException) as exc:
                await role_service.delete_role(None, 4, boss_user)
        assert "3 个用户" in str(exc.value.message)

    @pytest.mark.asyncio
    async def test_delete_success_cleans_permissions_and_cache(self, boss_user):
        """删除成功：清理权限关联 + 失效缓存 + 审计"""
        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=_role())), \
             patch.object(role_service.role_dao, "count_users_by_role", new=AsyncMock(return_value=0)), \
             patch.object(role_service.role_dao, "count_permissions_by_role", new=AsyncMock(return_value=5)), \
             patch.object(role_service.role_dao, "delete_role_permissions", new=AsyncMock()) as mock_del_perms, \
             patch.object(role_service.role_dao, "delete", new=AsyncMock(return_value=True)) as mock_delete, \
             patch.object(role_service, "invalidate_role_cache", new=AsyncMock()) as mock_invalidate:
            await role_service.delete_role(None, 4, boss_user)
        mock_del_perms.assert_awaited_once()
        mock_delete.assert_awaited_once()
        mock_invalidate.assert_awaited_once_with(4)


class TestAssignPermissions:
    @pytest.mark.asyncio
    async def test_invalid_permission_ids_rejected(self, boss_user):
        """无效权限 ID → 400"""
        role = _role()

        class FakeDB:
            async def execute(self, stmt):
                # 仅返回存在的 ID 集合
                return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [1, 2]))

        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=role)), \
             patch.object(role_service.role_dao, "get_permissions_by_role", new=AsyncMock(return_value=[])):
            with pytest.raises(BizException) as exc:
                await role_service.assign_permissions(FakeDB(), 4, [1, 999], boss_user)
        assert "不存在" in str(exc.value.message)

    @pytest.mark.asyncio
    async def test_assign_invalidates_cache(self, boss_user):
        """权限分配成功后立即失效缓存（实时生效）"""
        role = _role()

        class FakeDB:
            async def execute(self, stmt):
                return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [1, 2, 3]))

        with patch.object(role_service.role_dao, "get_by_id", new=AsyncMock(return_value=role)), \
             patch.object(role_service.role_dao, "get_permissions_by_role", new=AsyncMock(return_value=[])), \
             patch.object(role_service.role_dao, "delete_role_permissions", new=AsyncMock()), \
             patch.object(role_service.role_dao, "add_role_permissions", new=AsyncMock()) as mock_add, \
             patch.object(role_service, "invalidate_role_cache", new=AsyncMock()) as mock_invalidate:
            await role_service.assign_permissions(FakeDB(), 4, [3, 1, 2], boss_user)
        # 去重 + 排序后落库
        assert mock_add.await_args.args[2] == [1, 2, 3]
        mock_invalidate.assert_awaited_once_with(4)


class TestRoleAuthCache:
    @pytest.mark.asyncio
    async def test_cache_miss_falls_back_to_db(self):
        """缓存未命中 → 查 DB 并回写缓存"""
        fake_redis = AsyncMock()
        fake_redis.get.return_value = None
        fake_redis.set.return_value = True

        with patch.object(role_service, "redis_client", fake_redis), \
             patch.object(role_service.role_dao, "get_permission_codes_by_role",
                          new=AsyncMock(return_value=["salary:list", "chat:send"])), \
             patch.object(role_service.role_dao, "get_permission_paths_by_role",
                          new=AsyncMock(return_value=["/api/v1/salaries"])):
            snapshot = await role_service.get_role_auth(None, 2)

        assert snapshot["codes"] == ["salary:list", "chat:send"]
        assert snapshot["paths"] == ["/api/v1/salaries"]
        fake_redis.set.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_cache_hit_skips_db(self):
        """缓存命中 → 直接返回，不查 DB"""
        fake_redis = AsyncMock()
        fake_redis.get.return_value = '{"codes": ["salary:list"], "paths": ["/api/v1/salaries"]}'

        with patch.object(role_service, "redis_client", fake_redis), \
             patch.object(role_service.role_dao, "get_permission_codes_by_role", new=AsyncMock()) as mock_db:
            snapshot = await role_service.get_role_auth(None, 2)

        assert snapshot["codes"] == ["salary:list"]
        mock_db.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_redis_error_degrades_to_db(self):
        """Redis 异常时回退 DB 查询，权限校验不受影响"""
        fake_redis = AsyncMock()
        fake_redis.get.side_effect = Exception("redis down")
        fake_redis.set.side_effect = Exception("redis down")

        with patch.object(role_service, "redis_client", fake_redis), \
             patch.object(role_service.role_dao, "get_permission_codes_by_role",
                          new=AsyncMock(return_value=["salary:list"])) as mock_db, \
             patch.object(role_service.role_dao, "get_permission_paths_by_role",
                          new=AsyncMock(return_value=["/api/v1/salaries"])):
            snapshot = await role_service.get_role_auth(None, 2)

        assert snapshot["codes"] == ["salary:list"]
        mock_db.assert_awaited_once()
