"""公告模块服务层测试（C2）

覆盖：
1. 列表查询：员工仅见已发布且部门可见的公告，管理角色（boss/finance）见全部（含草稿/下架）
2. 详情查询：存在 / 不存在
3. 创建：自动注入 publisher_id 与 publish_time
4. 状态变更：发布/下架成功、目标不存在
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.services.announcement_service import (
    create_announcement,
    get_announcement,
    list_announcements,
    update_announcement_status,
)


def _ann(id: int = 1, **overrides) -> SimpleNamespace:
    """构造公告 ORM 实体替身（含服务层转换所需的全部字段）"""
    data = {
        "id": id,
        "title": "测试公告",
        "content": "公告正文",
        "publish_time": datetime(2026, 8, 1, 10, 0, 0),
        "status": 1,
        "department_scope": "all",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


class TestListAnnouncements:
    @pytest.mark.asyncio
    async def test_employee_only_sees_visible_published(self, employee_user):
        """员工仅见已发布且部门可见的公告（list_visible 按部门 + status=1 过滤）"""
        anns = [_ann(1, department_scope="all"), _ann(2, department_scope="技术部")]
        with patch(
            "app.services.announcement_service.announcement_dao.list_visible",
            new=AsyncMock(return_value=anns),
        ) as mock_visible, patch(
            "app.services.announcement_service.announcement_dao.list_all",
            new=AsyncMock(),
        ) as mock_all:
            result = await list_announcements(None, employee_user)

            mock_visible.assert_awaited_once_with(None, "技术部", status=1)
            mock_all.assert_not_awaited()
            # 返回结构：id/title/publish_time/status/department_scope
            assert result[0] == {
                "id": 1,
                "title": "测试公告",
                "publish_time": "2026-08-01T10:00:00",
                "status": 1,
                "department_scope": "all",
            }
            assert len(result) == 2

    @pytest.mark.asyncio
    @pytest.mark.parametrize("role_code", ["boss", "finance"])
    async def test_admin_sees_all_including_draft(self, role_code, make_user):
        """管理角色（boss/finance）见全部公告，含草稿/下架"""
        anns = [_ann(1, status=0), _ann(2, status=1), _ann(3, status=2)]
        admin = make_user(role_code)
        with patch(
            "app.services.announcement_service.announcement_dao.list_all",
            new=AsyncMock(return_value=anns),
        ) as mock_all, patch(
            "app.services.announcement_service.announcement_dao.list_visible",
            new=AsyncMock(),
        ) as mock_visible:
            result = await list_announcements(None, admin)

            mock_all.assert_awaited_once()
            mock_visible.assert_not_awaited()
            assert len(result) == 3


class TestGetAnnouncement:
    @pytest.mark.asyncio
    async def test_get_existing(self):
        ann = _ann(5, content="详情正文")
        with patch(
            "app.services.announcement_service.announcement_dao.get_by_id",
            new=AsyncMock(return_value=ann),
        ) as mock_get:
            result = await get_announcement(None, 5)
            mock_get.assert_awaited_once_with(None, 5)
            assert result["id"] == 5
            assert result["content"] == "详情正文"
            assert result["title"] == "测试公告"

    @pytest.mark.asyncio
    async def test_get_missing_returns_none(self):
        with patch(
            "app.services.announcement_service.announcement_dao.get_by_id",
            new=AsyncMock(return_value=None),
        ):
            assert await get_announcement(None, 999) is None


class TestCreateAnnouncement:
    @pytest.mark.asyncio
    async def test_create_injects_publisher_and_time(self, boss_user):
        """创建公告自动注入操作人 publisher_id 与服务器时间 publish_time"""
        with patch(
            "app.services.announcement_service.announcement_dao.create",
            new=AsyncMock(return_value=SimpleNamespace(id=10)),
        ) as mock_create:
            result = await create_announcement(None, boss_user, {
                "title": "新公告", "content": "正文", "department_scope": "财务部",
            })

            mock_create.assert_awaited_once()
            created = mock_create.await_args.args[1]
            assert created["publisher_id"] == boss_user.user_id
            assert "publish_time" in created  # 未传时默认服务器时间
            assert created["title"] == "新公告"
            assert result == {"id": 10}

    @pytest.mark.asyncio
    async def test_create_respects_explicit_status(self, boss_user):
        """显式传入 status=0（草稿）时不被覆盖"""
        with patch(
            "app.services.announcement_service.announcement_dao.create",
            new=AsyncMock(return_value=SimpleNamespace(id=11)),
        ) as mock_create:
            await create_announcement(None, boss_user, {
                "title": "草稿", "content": "x", "status": 0,
            })
            assert mock_create.await_args.args[1]["status"] == 0


class TestUpdateStatus:
    @pytest.mark.asyncio
    async def test_update_success(self):
        with patch(
            "app.services.announcement_service.announcement_dao.update",
            new=AsyncMock(return_value=SimpleNamespace(id=1, status=2)),
        ) as mock_update:
            result = await update_announcement_status(None, 1, 2)
            mock_update.assert_awaited_once_with(None, 1, {"status": 2})
            assert result == {"id": 1, "status": 2}

    @pytest.mark.asyncio
    async def test_update_missing_returns_none(self):
        with patch(
            "app.services.announcement_service.announcement_dao.update",
            new=AsyncMock(return_value=None),
        ):
            assert await update_announcement_status(None, 999, 2) is None
