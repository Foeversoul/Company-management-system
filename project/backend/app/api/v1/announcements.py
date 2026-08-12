"""公告管理路由"""
from fastapi import APIRouter, Depends

from app.api.deps import DbSession, CurrentUserDep, require_permission
from app.core.response import success
from app.schemas.announcement import AnnouncementCreate
from app.services import announcement_service

router = APIRouter(prefix="/announcements", tags=["公告管理"])


@router.get("", response_model=dict)
async def list_announcements(db: DbSession, user: CurrentUserDep):
    """查询公告：员工见已发布，管理角色见全部"""
    result = await announcement_service.list_announcements(db, user)
    return success(result)


@router.get("/{ann_id}", response_model=dict)
async def get_announcement(ann_id: int, db: DbSession, user: CurrentUserDep):
    """公告详情"""
    result = await announcement_service.get_announcement(db, ann_id)
    return success(result)


@router.post("", response_model=dict,
             dependencies=[Depends(require_permission("announcement:create"))])
async def create_announcement(req: AnnouncementCreate, db: DbSession, user: CurrentUserDep):
    """发布公告（finance/boss，权限码 announcement:create）"""
    result = await announcement_service.create_announcement(db, user, req.model_dump())
    return success(result, "公告发布成功")


@router.put("/{ann_id}/status", response_model=dict,
            dependencies=[Depends(require_permission("announcement:update"))])
async def update_status(ann_id: int, status: int, db: DbSession, user: CurrentUserDep):
    """更新公告状态（发布/下架，finance/boss，权限码 announcement:update）"""
    result = await announcement_service.update_announcement_status(db, ann_id, status)
    return success(result)
