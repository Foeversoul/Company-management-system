"""用户相关 DTO"""
from datetime import datetime

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    """创建用户"""
    username: str = Field(..., max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role_id: int
    real_name: str = Field(..., max_length=64)
    department: str | None = Field(None, max_length=64)


class UserUpdate(BaseModel):
    """更新用户"""
    real_name: str | None = Field(None, max_length=64)
    department: str | None = Field(None, max_length=64)
    role_id: int | None = None
    status: int | None = Field(None, ge=0, le=1)


class UserResponse(BaseModel):
    """用户响应（不含密码）"""
    id: int
    username: str
    role_id: int
    real_name: str
    department: str | None
    status: int
    create_time: datetime

    model_config = {"from_attributes": True}


class ChangePasswordRequest(BaseModel):
    """修改密码"""
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)
