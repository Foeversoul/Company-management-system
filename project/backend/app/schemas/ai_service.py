"""AI 服务管理相关 DTO"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ProviderValue = Literal["auto", "cloud", "dify"]


class SwitchProviderRequest(BaseModel):
    """切换 AI 服务提供商请求"""

    provider: ProviderValue = Field(..., description="目标提供商: auto/cloud/dify")


class ProviderInfo(BaseModel):
    """单个 AI 提供商元数据与实时可用性"""

    provider: str = Field(..., description="提供商标识: auto/cloud/dify")
    name: str = Field(..., description="展示名称")
    description: str = Field(..., description="特性说明")
    available: bool = Field(True, description="当前是否可用")


class ServiceStatusResponse(BaseModel):
    """AI 服务当前状态"""

    active_provider: str = Field(..., description="当前活跃提供商")
    providers: list[ProviderInfo] = Field(default_factory=list, description="全部提供商状态")
    updated_by: str | None = Field(None, description="最后更新人")
    updated_at: datetime | None = Field(None, description="最后更新时间")


class SwitchLogItem(BaseModel):
    """切换历史条目"""

    id: int = Field(..., description="记录 ID")
    operator_name: str = Field(..., description="操作人")
    from_provider: str = Field(..., description="切换前提供商")
    to_provider: str = Field(..., description="切换后提供商")
    status: str = Field(..., description="结果: success/failed/rolled_back")
    reason: str | None = Field(None, description="说明/失败原因")
    created_at: datetime = Field(..., description="切换时间")


class SwitchHistoryResponse(BaseModel):
    """切换历史分页响应"""

    total: int = Field(..., description="总记录数")
    page: int = Field(1, description="当前页码")
    page_size: int = Field(20, description="每页条数")
    items: list[SwitchLogItem] = Field(default_factory=list, description="当前页数据")


class SwitchResultResponse(BaseModel):
    """切换结果"""

    switched: bool = Field(..., description="是否发生实际切换")
    active_provider: str = Field(..., description="切换后的活跃提供商")
    message: str = Field(..., description="提示信息")
