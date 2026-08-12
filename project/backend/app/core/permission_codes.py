"""权限码常量定义

集中管理所有权限码与所需角色的映射，供 require_permission 校验。
boss 角色拥有全部权限（在 deps.require_permission 中自动放行）。

新增接口权限时：
1. 在此登记权限码 → 所需角色
2. 在数据库 permissions 表插入对应记录
3. 在 role_permissions 表为角色授权（决定前端 permissions 数组与登录返回）
"""
# 权限码 → 所需角色列表
PERMISSION_ROLE_MAP: dict[str, tuple[str, ...]] = {
    # 用户管理：boss 可管理全部；finance 仅可查看用户列表（供工资录入时选择员工）
    "user:list": ("boss", "finance"),
    # 工资管理：boss 与 finance 均可录入/修改/删除/核算（finance 负责全公司薪酬核算）
    "salary:create": ("boss", "finance"),
    "salary:update": ("boss", "finance"),
    "salary:delete": ("boss", "finance"),
    "salary:settle": ("boss", "finance"),
    # 公告管理：boss 与 finance 可发布、变更公告状态
    "announcement:create": ("boss", "finance"),
    "announcement:update": ("boss", "finance"),
}


def required_roles_for(code: str) -> tuple[str, ...] | None:
    """获取某权限码所需的角色列表，未知权限码返回 None"""
    return PERMISSION_ROLE_MAP.get(code)
