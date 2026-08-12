"""对话相关 DTO"""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import PageQuery


class ChatMessage(BaseModel):
    """对话消息"""
    role: str = Field(..., description="user 或 assistant")
    content: str


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: str = Field(..., description="会话 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    history: list[ChatMessage] = Field(default_factory=list, description="历史对话")
    # 手动指定模型，auto 表示走自动路由；保持默认值确保旧客户端零改动
    force_model: Literal["auto", "cloud", "rag"] = Field(
        default="auto", description="手动指定模型: auto/cloud/rag"
    )


class ChatResponse(BaseModel):
    """对话响应"""

    # 字段名 model_type 触发 pydantic "model_" 保护命名空间警告，显式关闭
    model_config = {"protected_namespaces": ()}

    session_id: str
    answer: str = Field(..., description="AI 回答")
    model_type: str = Field(..., description="使用的模型类型: cloud/rag")
    structured_data: dict[str, Any] | None = Field(None, description="结构化查询结果")
    consume_time: int = Field(0, description="耗时(ms)")


class StructuredOperation(BaseModel):
    """本地模型提取的结构化操作参数"""
    role_required: str = Field(..., description="所需角色: boss/finance/employee")
    operation_type: str = Field(..., description="操作类型: select/insert/update/delete")
    target_table: str = Field(..., description="目标表名")
    conditions: str = Field(..., description="查询条件 SQL 片段")
    confidence: float = Field(..., description="置信度")


class ModelInfo(BaseModel):
    """单个模型的元数据与实时状态"""
    target: str = Field(..., description="模型标识: cloud/rag")
    name: str = Field(..., description="展示名称")
    description: str = Field(..., description="特性说明")
    capabilities: list[str] = Field(default_factory=list, description="能力标签列表")
    available: bool = Field(True, description="当前是否可用")
    supports_stream: bool = Field(True, description="是否支持流式输出")
    latency_level: str = Field("低", description="延迟等级: 低/中/高")


class ModelListResponse(BaseModel):
    """模型列表响应"""
    models: list[ModelInfo] = Field(default_factory=list, description="可用模型列表")
    default: str = Field("auto", description="默认模型: auto")


class HistoryQuery(PageQuery):
    """对话历史查询参数（仅查询当前登录用户自己的记录）"""

    # 时间筛选（均传则需 start <= end；都不传时默认最近 24 小时）
    start_time: datetime | None = Field(None, description="起始时间（含）")
    end_time: datetime | None = Field(None, description="结束时间（含）")
    # 按会话过滤（可选）
    session_id: str | None = Field(None, max_length=64, description="会话 ID")

    @model_validator(mode="after")
    def validate_time_range(self):
        """校验时间范围合法：start 不得晚于 end"""
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.start_time > self.end_time
        ):
            raise ValueError("起始时间不能晚于结束时间")
        return self


class HistoryItem(BaseModel):
    """单条对话历史记录（含时间戳、提问与回答完整内容）"""

    # 字段名 model_type 会触发 pydantic "model_" 保护命名空间警告，显式关闭
    model_config = {"protected_namespaces": ()}

    id: int
    session_id: str
    role: str = Field(..., description="user 或 assistant")
    content: str = Field(..., description="消息内容")
    model_type: str | None = Field(None, description="AI 回答使用的模型: cloud/rag")
    consume_time: int | None = Field(None, description="本轮耗时(ms)")
    fallback_used: bool = Field(False, description="是否发生降级")
    created_at: datetime = Field(..., description="创建时间（东八区）")


class HistoryPage(BaseModel):
    """对话历史分页结果"""
    total: int
    page: int
    page_size: int
    items: list[HistoryItem]
