"""角色与权限管理业务服务

职责：
1. 角色 CRUD（创建/修改/删除），含防重名、内置角色保护、用户引用保护
2. 权限全量替换分配（记录 before/after 审计）
3. 角色权限实时读取（Redis 缓存 + DB 兜底），支撑"权限配置变更无需重新登录即生效"

内置角色（boss/finance/employee）为系统基础角色，禁止删除与修改编码，
避免破坏数据范围与静态权限语义。
"""
import json
import re

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizException, ErrorCode, NotFoundError
from app.core.redis_client import redis_client
from app.dao.permission_dao import permission_dao
from app.dao.role_dao import role_dao
from app.models.permission import Permission
from app.services import audit_service
from app.services.data_scope import CurrentUser

# 内置角色：不允许删除
BUILTIN_ROLE_CODES = ("boss", "finance", "employee")
# 角色编码格式：小写字母开头，仅允许小写字母/数字/下划线
ROLE_CODE_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
# 角色权限缓存：变更时主动失效，保证实时生效
ROLE_AUTH_CACHE_TTL = 300
ROLE_AUTH_CACHE_PREFIX = "role:auth:"


async def list_roles(db: AsyncSession) -> list[dict]:
    """角色列表（含权限数量与用户数量，供列表页展示权限状态与删除风险提示）"""
    roles = await role_dao.list_all(db, limit=100)
    items = []
    for r in roles:
        permission_count = await role_dao.count_permissions_by_role(db, r.id)
        user_count = await role_dao.count_users_by_role(db, r.id)
        items.append({
            "id": r.id,
            "role_code": r.role_code,
            "role_name": r.role_name,
            "description": r.description,
            "permission_count": permission_count,
            "user_count": user_count,
        })
    return items


async def list_permissions(db: AsyncSession) -> list[dict]:
    """全部权限列表（供角色分配时勾选展示）"""
    perms = await permission_dao.list_all(db, limit=100)
    return [
        {"id": p.id, "permission_code": p.permission_code, "permission_name": p.permission_name,
         "route_path": p.route_path, "method": p.method}
        for p in perms
    ]


async def get_role_permissions(db: AsyncSession, role_id: int) -> list[dict]:
    perms = await role_dao.get_permissions_by_role(db, role_id)
    return [
        {"id": p.id, "permission_code": p.permission_code, "permission_name": p.permission_name,
         "route_path": p.route_path, "method": p.method}
        for p in perms
    ]


async def create_role(db: AsyncSession, role_code: str, role_name: str, description: str | None, user: CurrentUser) -> dict:
    """创建角色（仅 boss）

    防重名：role_code 唯一（DB 唯一约束兜底）+ role_name 唯一（应用层校验）。
    """
    role_code = (role_code or "").strip()
    role_name = (role_name or "").strip()

    if not ROLE_CODE_RE.match(role_code):
        raise BizException(ErrorCode.PARAM_INVALID,
                           "角色编码需以小写字母开头，仅含小写字母/数字/下划线，长度 2~32")
    if not role_name:
        raise BizException(ErrorCode.PARAM_INVALID, "角色名称不能为空")
    if len(role_name) > 64:
        raise BizException(ErrorCode.PARAM_INVALID, "角色名称不能超过 64 个字符")

    if await role_dao.get_by_code(db, role_code) is not None:
        raise BizException(ErrorCode.PARAM_INVALID, f"角色编码 {role_code} 已存在")
    if await role_dao.get_by_name(db, role_name) is not None:
        raise BizException(ErrorCode.PARAM_INVALID, f"角色名称「{role_name}」已存在，请勿重复创建")

    role = await role_dao.create(db, {
        "role_code": role_code,
        "role_name": role_name,
        "description": (description or "").strip() or None,
    })
    await audit_service.record_operation(
        db, user.user_id, "create", "roles", role.id,
        None,
        {"role_code": role.role_code, "role_name": role.role_name, "description": role.description},
        user_name=user.real_name, module="role", result="success",
        detail=f"创建角色「{role.role_name}」（{role.role_code}）",
    )
    return {"id": role.id, "role_code": role.role_code, "role_name": role.role_name, "description": role.description}


async def update_role(db: AsyncSession, role_id: int, role_name: str, description: str | None, user: CurrentUser) -> dict:
    """修改角色基本信息（仅 boss）

    角色编码作为稳定系统标识不允许修改；内置角色名称也可修改，但编码保持锁定。
    """
    role = await role_dao.get_by_id(db, role_id)
    if role is None:
        raise NotFoundError("角色不存在")

    role_name = (role_name or "").strip()
    if not role_name:
        raise BizException(ErrorCode.PARAM_INVALID, "角色名称不能为空")
    if len(role_name) > 64:
        raise BizException(ErrorCode.PARAM_INVALID, "角色名称不能超过 64 个字符")

    # 防重名（排除自身）
    same_name = await role_dao.get_by_name(db, role_name)
    if same_name is not None and same_name.id != role_id:
        raise BizException(ErrorCode.PARAM_INVALID, f"角色名称「{role_name}」已存在，请勿重复创建")

    before = {"role_code": role.role_code, "role_name": role.role_name, "description": role.description}
    updated = await role_dao.update(db, role_id, {
        "role_name": role_name,
        "description": (description or "").strip() or None,
    })
    await audit_service.record_operation(
        db, user.user_id, "update", "roles", role_id,
        before,
        {"role_code": updated.role_code, "role_name": updated.role_name, "description": updated.description},
        user_name=user.real_name, module="role", result="success",
        detail=f"修改角色「{updated.role_name}」基本信息",
    )
    return {"id": updated.id, "role_code": updated.role_code,
            "role_name": updated.role_name, "description": updated.description}


async def delete_role(db: AsyncSession, role_id: int, user: CurrentUser) -> None:
    """删除角色（仅 boss）

    安全约束：
    1. 内置角色（boss/finance/employee）不可删除
    2. 角色下存在用户时不可删除（外键引用保护）
    """
    role = await role_dao.get_by_id(db, role_id)
    if role is None:
        raise NotFoundError("角色不存在")
    if role.role_code in BUILTIN_ROLE_CODES:
        raise BizException(ErrorCode.PARAM_INVALID, f"内置角色「{role.role_name}」不可删除")

    user_count = await role_dao.count_users_by_role(db, role_id)
    if user_count > 0:
        raise BizException(ErrorCode.PARAM_INVALID,
                           f"该角色下存在 {user_count} 个用户，请先调整这些用户的角色后再删除")

    permission_count = await role_dao.count_permissions_by_role(db, role_id)
    # 级联清理角色权限关联（物理删除角色时 role_permissions 通过事务内 delete 移除）
    await role_dao.delete_role_permissions(db, role_id)
    deleted = await role_dao.delete(db, role_id)
    if not deleted:
        raise NotFoundError("角色不存在")
    await invalidate_role_cache(role_id)

    await audit_service.record_operation(
        db, user.user_id, "delete", "roles", role_id,
        {"role_code": role.role_code, "role_name": role.role_name},
        None,
        user_name=user.real_name, module="role", result="success",
        detail=f"删除角色「{role.role_name}」（{role.role_code}），同时移除 {permission_count} 项权限关联",
    )


async def assign_permissions(
    db: AsyncSession, role_id: int, permission_ids: list[int], user: CurrentUser
) -> None:
    """为角色分配权限（全量替换：删除旧关联 + 插入新关联）

    权限调整属于敏感操作，记录 before/after 审计（旧权限 ID → 新权限 ID）。
    变更后清除角色权限缓存，使配置立即生效（无需用户重新登录）。
    """
    role = await role_dao.get_by_id(db, role_id)
    if role is None:
        raise NotFoundError("角色不存在")

    # 旧权限快照（before）
    old_perms = await role_dao.get_permissions_by_role(db, role_id)
    old_ids = sorted(p.id for p in old_perms)

    # 去重（保留首次出现顺序），避免重复权限码写入触发唯一约束
    unique_ids = list(dict.fromkeys(permission_ids))

    # 校验权限 ID 全部存在，防止写入脏关联数据
    if unique_ids:
        stmt = select(Permission.id).where(Permission.id.in_(unique_ids))
        result = await db.execute(stmt)
        exist_ids = set(result.scalars().all())
        invalid_ids = set(unique_ids) - exist_ids
        if invalid_ids:
            raise BizException(ErrorCode.PARAM_INVALID, f"权限 ID 不存在: {sorted(invalid_ids)}")
    else:
        exist_ids = set()

    new_ids = sorted(exist_ids)
    # 全量替换（事务内完成，get_db 会话在请求结束后统一 commit）
    await role_dao.delete_role_permissions(db, role_id)
    if exist_ids:
        await role_dao.add_role_permissions(db, role_id, new_ids)

    # 权限已变更，立即失效缓存使新权限实时生效
    await invalidate_role_cache(role_id)

    # 审计：记录权限调整前后对比（角色权限调整是可追溯性要求最高的操作之一）
    await audit_service.record_operation(
        db, user.user_id, "update", "role_permissions",
        role_id,
        {"role_id": role_id, "role_code": role.role_code, "permission_ids": old_ids},
        {"role_id": role_id, "role_code": role.role_code, "permission_ids": new_ids},
        user_name=user.real_name, module="role", result="success",
        detail=f"调整角色「{role.role_name}」权限：{len(old_ids)} 项 → {len(new_ids)} 项",
    )


# ===== 角色权限实时读取（Redis 缓存 + DB 兜底） =====

async def get_role_auth(db: AsyncSession, role_id: int) -> dict:
    """读取角色权限快照：{codes: [...], paths: [...]}

    优先读 Redis 缓存；未命中或 Redis 异常时回退 DB 查询。
    权限变更（assign_permissions/delete_role）后调用 invalidate_role_cache 失效缓存，
    从而保证"权限配置变更后无需用户重新登录即可生效"。
    """
    cache_key = f"{ROLE_AUTH_CACHE_PREFIX}{role_id}"
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception as e:
        logger.warning("角色权限缓存读取失败，回退 DB 查询: {}", e)

    codes = await role_dao.get_permission_codes_by_role(db, role_id)
    paths = await role_dao.get_permission_paths_by_role(db, role_id)
    snapshot = {"codes": codes, "paths": paths}

    try:
        await redis_client.set(cache_key, json.dumps(snapshot, ensure_ascii=False), ex=ROLE_AUTH_CACHE_TTL)
    except Exception as e:
        logger.warning("角色权限缓存写入失败（不影响校验）: {}", e)
    return snapshot


async def invalidate_role_cache(role_id: int) -> None:
    """失效角色权限缓存（权限分配/删除角色后调用）"""
    cache_key = f"{ROLE_AUTH_CACHE_PREFIX}{role_id}"
    try:
        await redis_client.delete(cache_key)
    except Exception as e:
        logger.warning("角色权限缓存失效失败: {}", e)
