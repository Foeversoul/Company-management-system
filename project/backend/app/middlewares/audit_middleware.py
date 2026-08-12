"""审计中间件

自动记录所有写操作（POST/PUT/DELETE）到 operation_logs 表，成功与失败均记录：
- 成功：result=success，记录操作人（ID+姓名）、模块、类型、内容摘要
- 失败（HTTP >= 400）：result=failed，从响应体提取失败原因（message）
- 使用独立数据库会话写入，不阻塞响应、不影响请求事务；写入失败只记日志
- 已由业务服务显式审计（带 before/after 明细）的接口，成功时跳过避免重复
"""
import json
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.database import AsyncSessionLocal
from app.dao.operation_log_dao import operation_log_dao

# 写方法 → 语义化操作类型
METHOD_TYPE = {"POST": "create", "PUT": "update", "DELETE": "delete"}

# 操作类型/模块中文名（detail 生成与展示友好）
TYPE_CN = {"create": "新增", "update": "修改", "delete": "删除"}
MODULE_CN = {
    "salary": "工资", "user": "用户", "role": "角色权限",
    "announcement": "公告", "chat": "AI对话", "auth": "认证",
    "system": "系统配置", "audit": "审计",
}

# 路径前缀 → 操作模块
MODULE_MAP = [
    ("/api/v1/salaries", "salary"),
    ("/api/v1/users", "user"),
    ("/api/v1/roles", "role"),
    ("/api/v1/announcements", "announcement"),
    ("/api/v1/chat", "chat"),
    ("/api/v1/auth", "auth"),
    ("/api/v1/ai-service", "system"),
    ("/api/v1/audit", "audit"),
]

# 业务服务已显式审计（含 before/after 明细）的路径前缀，成功时不再重复记录
EXPLICIT_AUDIT_PATHS = (
    "/api/v1/salaries",
    "/api/v1/chat/message",
    "/api/v1/ai-service/switch",
)


def _module(path: str) -> str:
    """从路径推断操作模块"""
    for prefix, module in MODULE_MAP:
        if path.startswith(prefix):
            return module
    return _target_table(path)


def _target_table(path: str) -> str:
    """从路径推断目标对象：/api/v1/salaries → salaries"""
    parts = [p for p in path.split("/") if p and not p.isdigit()]
    return parts[-1] if parts else "unknown"


def _target_id(path: str) -> int | None:
    """从路径末尾提取数字型 ID：/api/v1/salaries/3 → 3"""
    for p in reversed([p for p in path.split("/") if p]):
        if p.isdigit():
            return int(p)
    return None


def _detail(operation_type: str, module: str, target_id: int | None) -> str:
    """生成操作内容摘要（人类可读）"""
    name = MODULE_CN.get(module, module)
    suffix = f"记录#{target_id}" if target_id is not None else "数据"
    return f"{TYPE_CN.get(operation_type, operation_type)}{name}{suffix}"


async def _extract_message(response: Response) -> str | None:
    """从 JSON 响应体提取 message 作为失败原因（body 通常很小）"""
    try:
        data = json.loads(response.body)
        return str(data.get("message")) if data.get("message") else None
    except (ValueError, AttributeError):
        return None


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        operation_type = METHOD_TYPE.get(request.method)
        if operation_type is None:
            return await call_next(request)

        path = request.url.path
        # 业务已显式审计的接口：成功时跳过（失败仍需记录）
        if any(path.startswith(p) for p in EXPLICIT_AUDIT_PATHS):
            try:
                response = await call_next(request)
            except Exception:
                # 显式审计接口抛出未捕获异常：仍需记录失败（业务审计不会走到）
                await self._record_exception(request, path, operation_type)
                raise
            if response.status_code < 400:
                return response
            return await self._record_response(request, path, operation_type, response)

        try:
            response = await call_next(request)
        except Exception:
            # 未捕获异常（如 500）：call_next 抛异常导致后续不执行，需单独补记失败审计
            await self._record_exception(request, path, operation_type)
            raise

        return await self._record_response(request, path, operation_type, response)

    async def _record_exception(self, request: Request, path: str, operation_type: str) -> None:
        """记录未捕获异常产生的失败审计（异常类型作为失败原因）"""
        user = getattr(request.state, "user", None)
        if user is None:
            return  # 公开路径无登录用户，跳过
        module = _module(path)
        target_id = _target_id(path)
        async with AsyncSessionLocal() as db:
            try:
                await operation_log_dao.create_log(
                    db,
                    user_id=user.user_id,
                    user_name=user.real_name,
                    operation_type=operation_type,
                    target_table=_target_table(path),
                    target_id=target_id,
                    module=module,
                    result="failed",
                    error_message="服务器内部错误",
                    detail=_detail(operation_type, module, target_id),
                    ip_address=request.client.host if request.client else None,
                )
                await db.commit()
            except Exception as e:
                logger.warning("审计日志写入失败（不影响主流程）: {}", e)

    async def _record_response(self, request: Request, path: str, operation_type: str, response: Response) -> Response:
        """记录正常返回（含 >=400）的写操作审计"""
        failed = response.status_code >= 400

        # 失败响应：消费 body 提取失败原因（需重建 response 保持流可读）
        if failed:
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            response = Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
            error_message = await _extract_message(response)
        else:
            error_message = None

        user = getattr(request.state, "user", None)
        if user is None:
            # 公开路径（如登录接口）无登录用户，跳过（由业务服务显式记录认证事件）
            return response

        module = _module(path)
        target_id = _target_id(path)

        # 独立会话写入审计日志，避免与请求事务耦合；失败不影响主流程
        async with AsyncSessionLocal() as db:
            try:
                await operation_log_dao.create_log(
                    db,
                    user_id=user.user_id,
                    user_name=user.real_name,
                    operation_type=operation_type,
                    target_table=_target_table(path),
                    target_id=target_id,
                    module=module,
                    result="failed" if failed else "success",
                    error_message=error_message,
                    detail=_detail(operation_type, module, target_id),
                    ip_address=request.client.host if request.client else None,
                )
                await db.commit()
            except Exception as e:
                logger.warning("审计日志写入失败（不影响主流程）: {}", e)

        return response
