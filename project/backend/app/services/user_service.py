"""用户管理业务服务"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.dao.user_dao import user_dao
from app.services.data_scope import can_manage_users


async def create_user(db: AsyncSession, data: dict) -> dict:
    """创建用户"""
    data["password_hash"] = hash_password(data.pop("password"))
    user = await user_dao.create(db, data)
    return {"id": user.id, "username": user.username}


async def update_user(db: AsyncSession, user_id: int, data: dict) -> dict:
    """更新用户信息"""
    user = await user_dao.update(db, user_id, data)
    if user is None:
        return None
    return {"id": user.id}


async def change_password(db: AsyncSession, user_id: int, new_password: str) -> None:
    """修改密码"""
    await user_dao.update(db, user_id, {"password_hash": hash_password(new_password)})


async def get_user(db: AsyncSession, user_id: int) -> dict | None:
    user = await user_dao.get_by_id(db, user_id)
    if user is None:
        return None
    return {
        "id": user.id, "username": user.username, "real_name": user.real_name,
        "department": user.department, "role_id": user.role_id, "status": user.status,
    }


async def list_users(db: AsyncSession, skip: int = 0, limit: int = 20) -> list[dict]:
    users = await user_dao.list_all(db, skip, limit)
    return [
        {"id": u.id, "username": u.username, "real_name": u.real_name,
         "department": u.department, "role_id": u.role_id, "status": u.status}
        for u in users
    ]


async def delete_user(db: AsyncSession, user_id: int) -> bool:
    """删除用户"""
    return await user_dao.delete(db, user_id)
