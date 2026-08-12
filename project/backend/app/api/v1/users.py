"""用户管理路由"""
from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, CurrentUserDep, require_role, require_permission
from app.core.exceptions import BizException, ErrorCode
from app.core.response import success
from app.schemas.user import UserCreate, UserUpdate, ChangePasswordRequest
from app.services import user_service

router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get("", response_model=dict, dependencies=[Depends(require_permission("user:list"))])
async def list_users(
    db: DbSession,
    user: CurrentUserDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """用户列表（boss 全量；finance 只读，供工资录入选择员工）"""
    users = await user_service.list_users(db, (page - 1) * page_size, page_size)
    return success(users)


@router.post("", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def create_user(req: UserCreate, db: DbSession, user: CurrentUserDep):
    """创建用户（仅 boss）"""
    result = await user_service.create_user(db, req.model_dump())
    return success(result, "用户创建成功")


@router.get("/{user_id}", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def get_user(user_id: int, db: DbSession, user: CurrentUserDep):
    """查询用户详情"""
    result = await user_service.get_user(db, user_id)
    return success(result)


@router.put("/{user_id}", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def update_user(user_id: int, req: UserUpdate, db: DbSession, user: CurrentUserDep):
    """更新用户"""
    result = await user_service.update_user(db, user_id, req.model_dump(exclude_unset=True))
    return success(result, "更新成功")


@router.put("/{user_id}/password", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def change_password(user_id: int, req: ChangePasswordRequest, db: DbSession, user: CurrentUserDep):
    """修改密码"""
    await user_service.change_password(db, user_id, req.new_password)
    return success(None, "密码修改成功")


@router.delete("/{user_id}", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def delete_user(user_id: int, db: DbSession, user: CurrentUserDep):
    """删除用户（仅 boss，不能删除自己）"""
    if user.user_id == user_id:
        raise BizException(ErrorCode.PARAM_INVALID, "不能删除当前登录用户")
    deleted = await user_service.delete_user(db, user_id)
    if not deleted:
        raise BizException(ErrorCode.RESOURCE_NOT_FOUND, "用户不存在")
    return success(None, "用户删除成功")
