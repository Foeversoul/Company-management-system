"""通用 DTO：统一响应、分页、Token 模式"""
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseSchema(BaseModel, Generic[T]):
    """统一响应 DTO"""
    code: int = 0
    message: str = "success"
    data: T | None = None


class PageQuery(BaseModel):
    """分页查询参数"""
    page: int = Field(1, ge=1, description="页码")
    page_size: int = Field(20, ge=1, le=100, description="每页条数")


class PageResult(BaseModel, Generic[T]):
    """分页结果"""
    total: int
    page: int
    page_size: int
    items: list[T]


class TokenSchema(BaseModel):
    """Token 响应"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="过期秒数")


class IdSchema(BaseModel):
    """通用 ID 参数"""
    id: int
