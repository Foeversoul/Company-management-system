"""角色与权限 DTO"""
from pydantic import BaseModel, Field


class RoleResponse(BaseModel):
    id: int
    role_code: str
    role_name: str
    description: str | None
    model_config = {"from_attributes": True}


class PermissionResponse(BaseModel):
    id: int
    permission_code: str
    permission_name: str
    route_path: str
    method: str
    model_config = {"from_attributes": True}


class AssignPermissionsRequest(BaseModel):
    """为角色分配权限"""
    role_id: int
    permission_ids: list[int] = Field(..., description="权限 ID 列表")


class RoleCreate(BaseModel):
    """创建角色"""
    role_code: str = Field(..., min_length=2, max_length=32, description="角色编码（小写字母开头）")
    role_name: str = Field(..., min_length=1, max_length=64, description="角色名称")
    description: str | None = Field(None, max_length=255, description="角色描述")


class RoleUpdate(BaseModel):
    """修改角色基本信息（角色编码为稳定标识，不允许修改）"""
    role_name: str = Field(..., min_length=1, max_length=64, description="角色名称")
    description: str | None = Field(None, max_length=255, description="角色描述")
