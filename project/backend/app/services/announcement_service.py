"""公告业务服务"""
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.announcement_dao import announcement_dao
from app.services.data_scope import CurrentUser


async def list_announcements(db: AsyncSession, user: CurrentUser) -> list[dict]:
    """查询公告：
    - 普通员工：仅返回对本人部门可见的已发布公告
    - 管理角色（boss/finance）：返回全部公告（含草稿/下架），便于管理
    """
    dept = user.department or ""
    if user.role_code in ("boss", "finance"):
        anns = await announcement_dao.list_all(db)
    else:
        anns = await announcement_dao.list_visible(db, dept, status=1)
    return [
        {"id": a.id, "title": a.title, "publish_time": a.publish_time.isoformat(),
         "status": a.status, "department_scope": a.department_scope}
        for a in anns
    ]


async def get_announcement(db: AsyncSession, ann_id: int) -> dict | None:
    a = await announcement_dao.get_by_id(db, ann_id)
    if a is None:
        return None
    return {"id": a.id, "title": a.title, "content": a.content,
            "publish_time": a.publish_time.isoformat(), "status": a.status}


async def create_announcement(db: AsyncSession, user: CurrentUser, data: dict) -> dict:
    """创建公告（finance/boss 可发布）"""
    data["publisher_id"] = user.user_id
    # 发布时间以服务器时间为准，避免插入 NULL 导致序列化异常
    data.setdefault("publish_time", datetime.now())
    ann = await announcement_dao.create(db, data)
    return {"id": ann.id}


async def update_announcement_status(db: AsyncSession, ann_id: int, status: int) -> dict:
    """更新公告状态（发布/下架）"""
    ann = await announcement_dao.update(db, ann_id, {"status": status})
    if ann is None:
        return None
    return {"id": ann.id, "status": ann.status}
