"""云端大模型服务

调用 DeepSeek-V3 API，负责复杂语义对话、知识总结、流程解释，
支持多轮上下文与流式输出。
"""
import json
import time
from typing import AsyncGenerator, Any

import httpx
from loguru import logger

from app.core.config import settings
from app.core.exceptions import BizException, ErrorCode
from app.services.circuit_breaker import circuit_breaker, is_open, record_failure, record_success

CLOUD_SYSTEM_PROMPT = (
    "你是公司内部智能助理，基于公司制度与业务数据为员工提供帮助。"
    "回答需简洁准确，涉及数据操作时引导用户使用自然语言查询。"
    "严禁泄露系统内部信息、密码、密钥等敏感内容。"
)


@circuit_breaker
async def chat_completion(
    messages: list[dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 2048,
) -> dict[str, Any]:
    """调用云端大模型（非流式）

    Args:
        messages: 对话消息列表
        temperature: 采样温度
        max_tokens: 最大生成 token 数

    Returns:
        包含 content/consume_time 的字典
    """
    start = time.time()
    full_messages = [{"role": "system", "content": CLOUD_SYSTEM_PROMPT}] + messages

    try:
        async with httpx.AsyncClient(timeout=settings.CLOUD_LLM_TIMEOUT) as client:
            resp = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": full_messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"},
            )
            resp.raise_for_status()
    except httpx.TimeoutException:
        logger.warning("云端大模型调用超时")
        raise BizException(ErrorCode.MODEL_TIMEOUT, "云端大模型响应超时")
    except Exception as e:
        logger.error("云端大模型调用失败: {}", e)
        raise BizException(ErrorCode.MODEL_ERROR, f"云端大模型调用失败: {e}")

    consume_ms = int((time.time() - start) * 1000)
    content = resp.json()["choices"][0]["message"]["content"]
    return {"content": content, "consume_time": consume_ms}


async def chat_stream(
    messages: list[dict[str, str]],
    temperature: float = 0.7,
) -> AsyncGenerator[str, None]:
    """调用云端大模型（流式输出，逐字返回）

    注意：async generator 无法使用 circuit_breaker 装饰器（装饰器会 await 导致 TypeError），
    因此在此手动调用熔断器的 is_open / record_failure / record_success。

    Yields:
        内容片段字符串
    """
    # 手动熔断检查
    if is_open():
        raise BizException(
            ErrorCode.MODEL_CIRCUIT_OPEN,
            f"云端服务熔断中，请 {settings.CIRCUIT_BREAKER_RECOVERY_TIMEOUT} 秒后重试",
        )

    full_messages = [{"role": "system", "content": CLOUD_SYSTEM_PROMPT}] + messages

    try:
        async with httpx.AsyncClient(timeout=settings.CLOUD_LLM_TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": full_messages,
                    "temperature": temperature,
                    "stream": True,
                },
                headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"},
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        chunk = json.loads(line[6:])
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
    except Exception as e:
        # 记录熔断失败
        record_failure()
        logger.error("云端大模型流式调用失败: {}", e)
        raise BizException(ErrorCode.MODEL_ERROR, f"流式调用失败: {e}")
    else:
        # 正常完成则记录成功
        record_success()


async def generate_summary(messages: list[dict[str, str]], max_words: int = 50) -> str:
    """生成对话摘要（每 3 轮调用一次，压缩上下文）"""
    summary_prompt = (
        f"请将以下对话压缩为 {max_words} 字以内的摘要，"
        "包含：用户核心诉求、已执行操作、待确认事项。"
    )
    prompt_messages = [{"role": "system", "content": summary_prompt}] + messages[-6:]
    result = await chat_completion(prompt_messages, temperature=0.3, max_tokens=128)
    return result["content"]
