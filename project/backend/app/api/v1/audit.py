"""审计日志路由"""
import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.api.deps import DbSession, CurrentUserDep
from app.core.response import success
from app.services import audit_service
from app.utils.time_utils import now_cn

router = APIRouter(prefix="/audit", tags=["审计日志"])

# 导出表头（Excel/CSV 通用）
EXPORT_HEADERS = [
    "操作人ID", "操作人姓名", "操作模块", "操作类型", "目标对象", "目标ID",
    "操作内容", "操作结果", "失败原因", "IP地址", "操作时间",
]

# 操作类型 → 中文（展示/导出用）
TYPE_CN = {
    "create": "新增", "update": "修改", "delete": "删除",
    "select": "查询", "check": "权限检查", "settle": "核算",
    "POST": "新增", "PUT": "修改", "DELETE": "删除",
}


def _row(log: dict) -> list:
    """审计日志 → 导出行（类型/结果转为中文，空值补空串）"""
    return [
        log["user_id"], log["user_name"] or "", log["module"] or "",
        TYPE_CN.get(log["operation_type"], log["operation_type"]),
        log["target_table"] or "", log["target_id"] or "", log["detail"] or "",
        "成功" if log["result"] == "success" else "失败",
        log["error_message"] or "", log["ip_address"] or "", log["operate_time"] or "",
    ]


@router.get("/logs", response_model=dict)
async def list_logs(
    db: DbSession,
    user: CurrentUserDep,
    user_id: int | None = Query(None, description="操作人 ID"),
    operation_type: str | None = Query(None, description="操作类型 create/update/delete/select/check"),
    module: str | None = Query(None, description="操作模块 salary/user/role/auth/chat/system"),
    result: str | None = Query(None, description="操作结果 success/failed"),
    target_table: str | None = Query(None, description="目标对象"),
    start_time: datetime | None = Query(None, description="开始时间"),
    end_time: datetime | None = Query(None, description="结束时间"),
    keyword: str | None = Query(None, max_length=64, description="关键词（匹配内容/原因/目标）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """分页查询审计日志（boss 全量，其他角色仅自身）

    支持按操作人/操作类型/模块/结果/目标/时间范围/关键词组合筛选。
    """
    page_result = await audit_service.list_audit_logs(
        db, user,
        user_id=user_id, operation_type=operation_type, module=module,
        result=result, target_table=target_table,
        start_time=start_time, end_time=end_time, keyword=keyword,
        page=page, page_size=page_size,
    )
    return success(page_result)


@router.get("/logs/export")
async def export_logs(
    db: DbSession,
    user: CurrentUserDep,
    format: str = Query("csv", pattern="^(csv|xlsx)$", description="导出格式"),
    user_id: int | None = Query(None),
    operation_type: str | None = Query(None),
    module: str | None = Query(None),
    result: str | None = Query(None),
    target_table: str | None = Query(None),
    start_time: datetime | None = Query(None),
    end_time: datetime | None = Query(None),
    keyword: str | None = Query(None, max_length=64),
    limit: int = Query(10000, ge=1, le=50000, description="导出条数上限"),
):
    """导出审计日志（CSV / Excel），复用列表同一套筛选条件"""
    logs = await audit_service.export_audit_logs(
        db, user,
        user_id=user_id, operation_type=operation_type, module=module,
        result=result, target_table=target_table,
        start_time=start_time, end_time=end_time, keyword=keyword,
        limit=limit,
    )
    stamp = now_cn().strftime("%Y%m%d%H%M%S")

    if format == "xlsx":
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = "审计日志"
        ws.append(EXPORT_HEADERS)
        for log in logs:
            ws.append(_row(log))
        # 自适应列宽（限制最大宽度避免过宽）
        for col, cell in enumerate(ws[1], start=1):
            width = min(max(len(str(cell.value or "")) * 2 + 6, 10), 60)
            ws.column_dimensions[cell.column_letter].width = width

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        filename = f"audit_logs_{stamp}.xlsx"
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # CSV：utf-8-sig 编码，Excel 直接打开不乱码
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_HEADERS)
    for log in logs:
        writer.writerow(_row(log))
    content = buf.getvalue().encode("utf-8-sig")
    filename = f"audit_logs_{stamp}.csv"
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/permission-checks", response_model=dict)
async def list_permission_checks(
    db: DbSession,
    user: CurrentUserDep,
    user_id: int | None = Query(None),
    result: str | None = Query(None, description="success/denied 或 failed"),
    limit: int = Query(100, ge=1, le=500),
):
    """查询权限检查事件日志（boss 可查全部，其他仅查自己）"""
    result_data = await audit_service.list_permission_check_logs(
        db, user, user_id, result, limit
    )
    return success(result_data)
