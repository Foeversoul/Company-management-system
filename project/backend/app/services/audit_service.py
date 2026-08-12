"""审计日志业务服务"""
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.operation_log_dao import operation_log_dao
from app.services.data_scope import CurrentUser
from app.schemas.common import PageResult


def _serialize_log(log) -> dict:
    """审计日志 ORM 实体 → API 字典（时间 ISO 化，JSON 字段原样透传）"""
    return {
        "id": log.id,
        "user_id": log.user_id,
        "user_name": log.user_name,
        "module": log.module,
        "operation_type": log.operation_type,
        "target_table": log.target_table,
        "target_id": log.target_id,
        "detail": log.detail,
        "result": log.result,
        "error_message": log.error_message,
        "before_data": log.before_data,
        "after_data": log.after_data,
        "ip_address": log.ip_address,
        "operate_time": log.operate_time.isoformat() if log.operate_time else None,
    }


def _apply_scope(user: CurrentUser, filters: dict) -> dict:
    """数据范围控制：boss 可查全部，其他角色强制仅查自身操作"""
    if user.role_code != "boss":
        filters = dict(filters)
        filters["user_id"] = user.user_id
    return filters


async def list_audit_logs(
    db: AsyncSession,
    user: CurrentUser,
    *,
    user_id: int | None = None,
    operation_type: str | None = None,
    module: str | None = None,
    result: str | None = None,
    target_table: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PageResult:
    """分页查询审计日志（boss 全量，其他角色仅自身）

    支持按操作人/操作类型/模块/结果/目标/时间范围/关键词组合筛选，
    列表与总数同条件，保证分页统计准确。
    """
    filters = _apply_scope(user, {
        "user_id": user_id,
        "operation_type": operation_type,
        "module": module,
        "result": result,
        "target_table": target_table,
        "start_time": start_time,
        "end_time": end_time,
        "keyword": keyword,
    })
    rows, total = await operation_log_dao.search(
        db, page=page, page_size=page_size, **filters
    )
    return PageResult(
        total=total, page=page, page_size=page_size,
        items=[_serialize_log(l) for l in rows],
    )


async def export_audit_logs(
    db: AsyncSession,
    user: CurrentUser,
    *,
    user_id: int | None = None,
    operation_type: str | None = None,
    module: str | None = None,
    result: str | None = None,
    target_table: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    keyword: str | None = None,
    limit: int = 10000,
) -> list[dict]:
    """导出审计日志（复用同一套筛选条件，一次取回上限内的全量数据）"""
    filters = _apply_scope(user, {
        "user_id": user_id,
        "operation_type": operation_type,
        "module": module,
        "result": result,
        "target_table": target_table,
        "start_time": start_time,
        "end_time": end_time,
        "keyword": keyword,
    })
    rows, _ = await operation_log_dao.search(
        db, page=1, page_size=limit, **filters
    )
    return [_serialize_log(l) for l in rows]


async def record_operation(
    db: AsyncSession,
    user_id: int,
    operation_type: str,
    target_table: str,
    target_id: int | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_name: str | None = None,
    module: str | None = None,
    result: str = "success",
    error_message: str | None = None,
    detail: str | None = None,
) -> None:
    """记录操作审计（供中间件与其他服务调用）

    参数向后兼容：不传新增维度参数时仅记录基础信息。
    """
    await operation_log_dao.create_log(
        db, user_id, operation_type, target_table, target_id,
        before_data, after_data, ip_address,
        user_name, module, result, error_message, detail,
    )


async def list_permission_check_logs(
    db: AsyncSession,
    user: CurrentUser,
    user_id: int | None = None,
    result: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """查询权限检查事件日志（boss 可查全部，其他仅查自己）"""
    if user.role_code != "boss":
        user_id = user.user_id
    logs = await operation_log_dao.list_permission_checks(db, user_id, result, limit)
    return [
        {"id": l.id, "user_id": l.user_id, "user_name": l.user_name,
         "operation_type": l.operation_type, "target_table": l.target_table,
         "target_id": l.target_id, "detail": l.detail, "result": l.result,
         "error_message": l.error_message,
         "after_data": l.after_data, "operate_time": l.operate_time.isoformat(),
         "ip_address": l.ip_address}
        for l in logs
    ]
