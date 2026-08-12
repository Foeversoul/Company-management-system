"""公告 DTO"""
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import PageQuery


class AnnouncementCreate(BaseModel):
    title: str = Field(..., max_length=255)
    content: str
    department_scope: str = Field("all", description="可见部门，逗号分隔或 all")
    status: int = Field(1, ge=0, le=2, description="发布状态: 1发布（默认）0草稿 2下架")


class AnnouncementUpdate(BaseModel):
    title: str | None = Field(None, max_length=255)
    content: str | None = None
    status: int | None = Field(None, ge=0, le=2, description="0草稿 1发布 2下架")


class AnnouncementQuery(PageQuery):
    department: str | None = None
    status: int | None = None


class AnnouncementResponse(BaseModel):
    id: int
    title: str
    content: str
    publisher_id: int
    publish_time: datetime
    status: int
    department_scope: str
    model_config = {"from_attributes": True}
