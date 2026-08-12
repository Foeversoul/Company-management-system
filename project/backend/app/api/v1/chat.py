"""AI 对话路由

支持普通对话、SSE 流式对话与对话历史查询。
"""
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import DbSession, CurrentUserDep
from app.core.response import success
from app.schemas.chat import ChatRequest, HistoryQuery
from app.services import chat_service, history_service, model_registry, rate_limiter

router = APIRouter(prefix="/chat", tags=["AI 对话"])


@router.get("/models", response_model=dict)
async def list_models(user: CurrentUserDep):
    """获取可用模型列表及实时可用性"""
    models = await model_registry.list_models()
    return success({"models": models, "default": "auto"})


@router.get("/history", response_model=dict)
async def get_history(
    db: DbSession,
    user: CurrentUserDep,
    q: HistoryQuery = Depends(),
):
    """分页查询当前用户对话历史（默认最近 24 小时，支持时间段筛选）

    - 仅返回当前登录用户自己的记录（强制 user_id 隔离）
    - 参数：page/page_size/start_time/end_time/session_id
    """
    # 历史查询属读接口，走 read 限流分组，不与 chat 对话配额互相挤占
    await rate_limiter.check_rate_limit(user.user_id, "read")
    result = await history_service.list_history(db, user, q)
    return success(result.model_dump())


@router.post("/send", response_model=dict)
async def send_message(req: ChatRequest, db: DbSession, user: CurrentUserDep):
    """发送对话消息（非流式）"""
    result = await chat_service.chat(db, user, req.session_id, req.message, req.force_model)
    return success(result)


@router.post("/stream")
async def stream_message(req: ChatRequest, db: DbSession, user: CurrentUserDep):
    """发送对话消息（SSE 流式输出）"""
    async def event_stream():
        async for chunk in chat_service.chat_stream(
            db, user, req.session_id, req.message, req.force_model
        ):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
