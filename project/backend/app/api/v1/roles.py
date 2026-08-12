"""角色与权限路由

角色权限管理模块（仅 boss 可操作）：
- 角色列表 / 创建 / 修改 / 删除
- 权限列表 / 角色权限查询 / 权限全量分配
权限配置变更后清除 Redis 缓存，实时生效（无需用户重新登录）。
"""
from fastapi import APIRouter, Depends

from app.api.deps import (
    CurrentUserDep,
    DbSession,
    require_permission,
    require_role,
)
from app.core.response import success
from app.schemas.role import AssignPermissionsRequest, RoleCreate, RoleUpdate
from app.services import role_service

router = APIRouter(prefix="/roles", tags=["角色权限"])


@router.get("", response_model=dict, dependencies=[Depends(require_permission("user:list"))])
async def list_roles(db: DbSession, user: CurrentUserDep):
    """角色列表（boss / finance 需要，供用户管理页面的角色下拉选择）

    返回每个角色的权限数量与用户数量，供角色管理列表页展示权限状态与删除风险提示。
    """
    result = await role_service.list_roles(db)
    return success(result)


@router.post("", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def create_role(req: RoleCreate, db: DbSession, user: CurrentUserDep):
    """创建角色（仅 boss，防重名）"""
    result = await role_service.create_role(db, req.role_code, req.role_name, req.description, user)
    return success(result, "角色创建成功")


@router.put("/{role_id}", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def update_role(role_id: int, req: RoleUpdate, db: DbSession, user: CurrentUserDep):
    """修改角色基本信息（仅 boss，角色编码为稳定标识不可修改）"""
    result = await role_service.update_role(db, role_id, req.role_name, req.description, user)
    return success(result, "角色修改成功")


@router.delete("/{role_id}", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def delete_role(role_id: int, db: DbSession, user: CurrentUserDep):
    """删除角色（仅 boss，内置角色与存在用户的角色不可删除）"""
    await role_service.delete_role(db, role_id, user)
    return success(None, "角色删除成功")


@router.get("/permissions", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def list_all_permissions(db: DbSession, user: CurrentUserDep):
    """全部权限列表（仅 boss，供角色分配时勾选）"""
    result = await role_service.list_permissions(db)
    return success(result)


@router.get("/{role_id}/permissions", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def get_role_permissions(role_id: int, db: DbSession, user: CurrentUserDep):
    """查询角色当前权限（仅 boss）"""
    result = await role_service.get_role_permissions(db, role_id)
    return success(result)


@router.post("/permissions", response_model=dict, dependencies=[Depends(require_role("boss"))])
async def assign_permissions(req: AssignPermissionsRequest, db: DbSession, user: CurrentUserDep):
    """为角色分配权限（全量替换，仅 boss）

    变更后权限实时生效，该角色下用户无需重新登录。
    """
    await role_service.assign_permissions(db, req.role_id, req.permission_ids, user)
    return success(None, "权限分配成功")
