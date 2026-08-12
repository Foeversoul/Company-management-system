"""对话编排主服务

作为 AI 链路的编排中心，串联以下流程：
1. 限流检查 → 2. Prompt 注入检测 → 3. 查询缓存
4. 取记忆上下文 → 5. 模型路由决策 → 6. 调用对应 LLM
7. 写入记忆与审计 → 8. 更新缓存

职责单一：仅做编排，不实现具体 LLM 调用逻辑（在各 LLM 服务中）。
"""
import asyncio
import re
import time
from typing import Any, AsyncGenerator

from loguru import logger

from app.dao.operation_log_dao import operation_log_dao
from app.tasks.summary_tasks import generate_summary_task
from app.services import (
    ai_service,
    cache_service,
    cloud_llm_service,
    history_service,
    memory_service,
    model_registry,
    model_router,
    prompt_guard,
    rag_service,
    rate_limiter,
    summary_service,
)
from app.services.data_scope import CurrentUser


async def _trigger_summarize(user_id: int, session_id: str) -> None:
    """后台触发摘要生成：优先经 Celery worker 执行，worker 不可用时回退同步

    user_id 用于会话命名空间隔离，保证摘要只归属当前用户。
    """
    try:
        generate_summary_task.delay(user_id, session_id)
    except Exception as e:
        logger.warning("Celery 摘要任务触发失败，回退同步执行: {}", e)
        await summary_service.maybe_summarize(user_id, session_id)


async def chat(
    db,
    user: CurrentUser,
    session_id: str,
    message: str,
    force_model: str = "auto",
) -> dict[str, Any]:
    """对话主流程（非流式）

    Args:
        force_model: 手动指定模型，auto 表示自动路由

    Returns:
        包含 answer/model_type/consume_time/fallback_used 的字典
    """
    start = time.time()

    # 1. 限流检查
    await rate_limiter.check_rate_limit(user.user_id)

    # 2. Prompt 注入检测
    prompt_guard.detect_injection(message)

    # 3. 查询缓存
    cached = await cache_service.get(user.user_id, message, force_model)
    if cached:
        logger.info("用户 {} 命中缓存", user.user_id)
        await memory_service.save_message(user.user_id, session_id, "user", message)
        await memory_service.save_message(user.user_id, session_id, "assistant", cached["answer"])
        await _audit_log(db, user, session_id, message)
        # 缓存命中的回答同样需要落库历史，保证记录完整可查
        await _save_history(
            db, user.user_id, session_id, message, cached.get("answer", ""),
            model_type=cached.get("model_type"),
            consume_time=cached.get("consume_time"),
            fallback_used=cached.get("fallback_used", False),
        )
        return cached

    # 4. 取记忆上下文
    history = await memory_service.build_context(user.user_id, session_id)

    # 5. 模型路由决策（auto 时遵循全局 AI 服务提供商）
    decision = await _resolve_decision(force_model, message, db)

    # 6. 调用对应 LLM（带降级保护）
    result, actual_target, fallback_used = await _resolve_with_fallback(
        decision.target, message, user, history
    )

    # 7. 写入记忆
    consume_ms = int((time.time() - start) * 1000)
    result["consume_time"] = consume_ms
    result["fallback_used"] = fallback_used
    result["model_type"] = actual_target.value
    await memory_service.save_message(user.user_id, session_id, "user", message)
    await memory_service.save_message(user.user_id, session_id, "assistant", result["answer"])
    await _audit_log(db, user, session_id, message)
    # 落库对话历史（独立事务，失败不影响主流程）
    await _save_history(
        db, user.user_id, session_id, message, result["answer"],
        model_type=result["model_type"],
        consume_time=consume_ms,
        fallback_used=fallback_used,
    )

    # 8. 后台触发摘要生成（Celery worker 执行，不阻塞响应）
    await _trigger_summarize(user.user_id, session_id)

    # 9. 更新缓存
    await cache_service.set_cache(user.user_id, message, result, force_model=force_model)

    return result


async def chat_stream(
    db,
    user: CurrentUser,
    session_id: str,
    message: str,
    force_model: str = "auto",
) -> AsyncGenerator[str, None]:
    """对话流式输出"""
    await rate_limiter.check_rate_limit(user.user_id)
    prompt_guard.detect_injection(message)
    history = await memory_service.build_context(user.user_id, session_id)
    full_messages = history + [{"role": "user", "content": message}]

    decision = await _resolve_decision(force_model, message, db)
    actual_target = decision.target

    collected: list[str] = []
    start = time.time()

    async def _finalize() -> None:
        try:
            full_answer = "".join(collected)
            await memory_service.save_message(user.user_id, session_id, "user", message)
            await memory_service.save_message(user.user_id, session_id, "assistant", full_answer)
            await _audit_log(db, user, session_id, message)
            # 落库对话历史（独立事务，失败不影响主流程）
            await _save_history(
                db, user.user_id, session_id, message, full_answer,
                model_type=actual_target.value,
                consume_time=int((time.time() - start) * 1000),
                fallback_used=(actual_target != decision.target),
            )
            await _trigger_summarize(user.user_id, session_id)
        except Exception as e:
            logger.warning("流式对话持久化失败: session={} err={}", session_id, e)

    try:
        try:
            async for chunk in _dispatch_stream(actual_target, full_messages, user, history, message):
                collected.append(chunk)
                yield chunk
        except Exception as e:
            fallback = model_registry.FALLBACK_CHAIN.get(actual_target, model_router.RouteTarget.CLOUD)
            if fallback != actual_target:
                logger.warning("模型 {} 流式调用失败({})，降级到 {}", actual_target.value, e, fallback.value)
                actual_target = fallback
                yield f"[fallback:{fallback.value}]"
                async for chunk in _dispatch_stream(actual_target, full_messages, user, history, message):
                    collected.append(chunk)
                    yield chunk
            else:
                raise
    finally:
        if collected:
            try:
                await asyncio.shield(_finalize())
            except BaseException:
                pass


async def _resolve_decision(
    force_model: str,
    message: str,
    db=None,
) -> model_router.RouteDecision:
    """模型路由决策

    手动指定（force_model != auto）优先；auto 时遵循全局 AI 服务提供商：
    - 全局 = cloud → 全部走云端 AI
    - 全局 = dify  → 全部走 Dify 平台
    - 全局 = auto  → 保持现有关键词智能路由
    """
    if force_model != "auto":
        return await model_router.resolve_target(force_model, message)

    provider = await ai_service.get_active_provider(db=db)
    if provider == ai_service.AIProvider.CLOUD:
        return model_router.RouteDecision(
            target=model_router.RouteTarget.CLOUD,
            reason="全局 AI 服务提供商: 云端 AI",
        )
    if provider == ai_service.AIProvider.DIFY:
        return model_router.RouteDecision(
            target=model_router.RouteTarget.RAG,
            reason="全局 AI 服务提供商: Dify 平台",
        )
    return await model_router.route(message)


async def _dispatch(
    target: model_router.RouteTarget,
    message: str,
    user: CurrentUser,
    history: list[dict],
) -> dict[str, Any]:
    """根据路由目标调用对应 AI 服务（统一抽象层入口）"""
    provider = (
        ai_service.AIProvider.DIFY
        if target == model_router.RouteTarget.RAG
        else ai_service.AIProvider.CLOUD
    )
    result = await ai_service.provider_chat(provider, message, user, history)
    return {
        "answer": result["answer"],
        "model_type": target.value,
        "sources": result.get("sources", []),
    }


async def _resolve_with_fallback(
    target: model_router.RouteTarget,
    message: str,
    user: CurrentUser,
    history: list[dict],
) -> tuple[dict[str, Any], model_router.RouteTarget, bool]:
    """带降级保护的调用

    RAG 失败时：返回领域化兜底话术（不含"无法回答"字样），不降级到 CLOUD。
    因为云端模型不了解公司内部制度，降级给出的是无关答案，不如引导用户。
    """
    try:
        result = await _dispatch(target, message, user, history)
        return result, target, False
    except Exception as e:
        if target == model_router.RouteTarget.RAG:
            # RAG 失败 → 使用带领域引导的兜底，不降级
            logger.warning("RAG 调用失败({})，使用领域兜底话术", e)
            fallback_answer = rag_service.build_fallback(message)
            return {
                "answer": fallback_answer,
                "model_type": "rag",
                "sources": [],
                "fallback_used": True,
            }, target, True

        # CLOUD 失败 → 按降级链
        fallback = model_registry.FALLBACK_CHAIN.get(target, model_router.RouteTarget.CLOUD)
        if fallback == target:
            raise
        logger.warning("模型 {} 调用失败({})，降级到 {}", target.value, e, fallback.value)
        result = await _dispatch(fallback, message, user, history)
        return result, fallback, True


async def _dispatch_stream(
    target: model_router.RouteTarget,
    full_messages: list[dict],
    user: CurrentUser,
    history: list[dict],
    message: str,
) -> AsyncGenerator[str, None]:
    """流式分派器"""
    if target == model_router.RouteTarget.CLOUD:
        async for chunk in cloud_llm_service.chat_stream(full_messages):
            yield chunk
        return

    try:
        async for chunk in rag_service.query_rag_stream(
            message, user.user_id, user.role_code, user.department, history
        ):
            yield chunk
        return
    except Exception as e:
        logger.warning("RAG 真流式失败({})，回退伪流式", e)

    rag_result = await rag_service.query_rag(
        message, user.user_id, user.role_code, user.department, history
    )
    answer = rag_result["answer"]
    segments = re.split(r'(?<=[。！？\n])', answer)
    for seg in segments:
        if seg.strip():
            yield seg


async def _audit_log(db, user: CurrentUser, session_id: str, message: str) -> None:
    """写入操作审计日志"""
    try:
        await operation_log_dao.create_log(
            db,
            user_id=user.user_id,
            user_name=user.real_name,
            operation_type="select",
            target_table="chat",
            module="chat",
            result="success",
            detail=f"AI 对话提问：{message[:50]}",
            after_data={"session_id": session_id, "message": message[:200]},
            ip_address=None,
        )
    except Exception as e:
        logger.warning("审计日志写入失败: {}", e)


async def _save_history(
    db,
    user_id: int,
    session_id: str,
    message: str,
    answer: str,
    model_type: str | None = None,
    consume_time: int | None = None,
    fallback_used: bool = False,
) -> None:
    """落库一轮对话历史（user + assistant 两条记录）

    由 history_service.save_conversation 内部独立事务执行，
    落库失败仅记日志，不影响对话主流程。
    """
    await history_service.save_conversation(db, user_id, session_id, "user", message)
    await history_service.save_conversation(
        db, user_id, session_id, "assistant", answer,
        model_type=model_type,
        consume_time=consume_time,
        fallback_used=fallback_used,
    )
