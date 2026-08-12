"""审计日志 DTO"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.schemas.common import PageQuery


class AuditLogQuery(PageQuery):
    """审计日志查询"""
    user_id: int | None = None
    operation_type: str | None = None
    target_table: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None


class AuditLogResponse(BaseModel):
    id: int
    user_id: int
    operation_type: str
    target_table: str
    target_id: int | None
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
    operate_time: datetime
    ip_address: str | None
    model_config = {"from_attributes": True}
