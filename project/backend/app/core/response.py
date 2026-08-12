"""统一响应格式模块

所有接口统一返回 {code, message, data} 结构，便于前端处理与错误码标准化。
"""
from typing import Any, Generic, Optional, TypeVar

from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

T = TypeVar("T")


class UTF8JSONResponse(JSONResponse):
    """显式声明 charset=utf-8，避免客户端使用错误编码解码中文

    FastAPI 默认的 JSONResponse 只设置 Content-Type: application/json，
    不带 charset，导致 PowerShell 5.1 等客户端用系统默认编码（GBK/Latin-1）解码。
    """
    media_type = "application/json; charset=utf-8"


class ResponseModel(BaseModel, Generic[T]):
    """统一响应模型"""

    code: int = Field(0, description="业务状态码，0 表示成功，非 0 表示业务错误")
    message: str = Field("success", description="提示信息")
    data: Optional[T] = Field(None, description="业务数据")


class PageModel(BaseModel, Generic[T]):
    """分页数据模型"""

    total: int = Field(..., description="总记录数")
    page: int = Field(1, description="当前页码")
    page_size: int = Field(20, description="每页条数")
    items: list[T] = Field(default_factory=list, description="当前页数据")


def success(data: Any = None, message: str = "success") -> dict:
    """成功响应"""
    return {"code": 0, "message": message, "data": data}


def error(code: int, message: str, data: Any = None) -> dict:
    """错误响应"""
    return {"code": code, "message": message, "data": data}
