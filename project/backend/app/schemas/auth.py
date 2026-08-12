"""认证相关 DTO"""
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., min_length=1, max_length=64, description="用户名")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class LoginResponse(BaseModel):
    """登录响应"""
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str
    real_name: str
    role_code: str
    role_name: str
    permissions: list[str] = Field(default_factory=list, description="权限编码列表")


class RefreshTokenRequest(BaseModel):
    """刷新 Token 请求"""
    refresh_token: str


class LogoutResponse(BaseModel):
    """登出响应"""
    message: str = "已退出登录"
