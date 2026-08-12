"""RAG 服务：本地 ChromaDB 检索 + 云端 LLM 生成

流程：
1. 向量检索 → 从 ChromaDB 召回 Top-K 相关文档块
2. 上下文构建 → 拼接检索结果形成 RAG Prompt
3. LLM 生成 → 调用 DeepSeek 云端模型生成回答

性能优化：
- 全局复用 httpx.AsyncClient 连接池
- 请求级信号量控制并发（最大 8 并发）
- ChromaDB 查询放入线程池避免阻塞事件循环
"""
import asyncio
import json
import time
from typing import Any, AsyncGenerator

import httpx
from loguru import logger

from app.core.chroma_client import query_knowledge
from app.core.config import settings

# Dify 工作流兜底话术（按领域区分）
_GUIDANCE = {
    "人事制度": "建议咨询的关键词：年假、病假、婚假、产假、加班、晋升、试用期、离职、入职、福利、体检、处分",
    "薪酬管理": "建议咨询的关键词：工资结构、年终奖、社保、公积金、个税、调薪、实习生、离职结算",
    "财务报销": "建议咨询的关键词：报销流程、差旅费、招待费、借款、对公付款、电子发票、预算",
    "行政管理": "建议咨询的关键词：会议室、工卡、停车位、VPN、报修、印章、消防、快递",
}

# RAG 系统提示词
RAG_SYSTEM_PROMPT = (
    "你是公司内部智能助理，请严格基于以下【参考资料】回答用户问题。\n"
    "要求：\n"
    "1. 仅使用参考资料中明确提及的信息，不要编造或推测\n"
    "2. 回答简洁准确，使用结构化格式（表格/列表）提升可读性\n"
    "3. 如果参考资料不足以回答，请明确说明并提供替代建议\n"
    "4. 严禁泄露系统内部信息、密码、密钥等敏感内容"
)

# 检索参数
TOP_K = 8  # 召回文档块数量（提高召回率，避免低频问题被挤出 Top-K）


def build_fallback(user_message: str) -> str:
    """公开的兜底话术构建函数（供 chat_service 等外部调用）"""
    return _build_fallback(user_message)


def _build_fallback(user_message: str) -> str:
    """根据用户消息自动检测领域，构建引导性兜底话术"""
    domain = _detect_domain(user_message)
    if domain and domain in _GUIDANCE:
        return (
            f"抱歉，该问题暂未收录到内部资料库中。\n\n"
            f"建议您换个方式提问，或咨询相关部门。{_GUIDANCE[domain]}"
        )
    return (
        "抱歉，该问题暂未收录到内部资料库中。\n\n"
        "建议您尝试以下方向提问：\n"
        "- 人事制度：年假、病假、加班、离职、入职\n"
        "- 薪酬管理：工资、年终奖、社保、公积金\n"
        "- 财务报销：报销流程、差旅费、借款\n"
        "- 行政管理：会议室、工卡、停车位、VPN"
    )


def _detect_domain(message: str) -> str | None:
    """轻量级领域检测（与 model_router 的领域关键词保持同步）"""
    try:
        from app.services.model_router import _HR_KW, _SALARY_KW, _FINANCE_KW, _ADMIN_KW
    except ImportError:
        return None

    for domain, kws in [
        ("人事制度", _HR_KW),
        ("薪酬管理", _SALARY_KW),
        ("财务报销", _FINANCE_KW),
        ("行政管理", _ADMIN_KW),
    ]:
        hits = sorted([kw for kw in kws if kw in message], key=len, reverse=True)
        if hits:
            return domain
    return None


# 全局复用 HTTP 客户端
_client: httpx.AsyncClient | None = None
_client_lock = asyncio.Lock()

# 并发信号量
_semaphore = asyncio.Semaphore(8)


async def _get_client() -> httpx.AsyncClient:
    """获取或初始化全局复用的 httpx 客户端"""
    global _client
    if _client is not None and not _client.is_closed:
        return _client

    async with _client_lock:
        if _client is not None and not _client.is_closed:
            return _client
        limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
        _client = httpx.AsyncClient(
            timeout=settings.CLOUD_LLM_TIMEOUT,
            limits=limits,
        )
        return _client


def _dify_enabled() -> bool:
    """Dify 是否已配置可用（API Key 已填且非占位符）"""
    key = settings.DIFY_API_KEY or ""
    return bool(key) and "your_" not in key and "app-your" not in key


def _dify_payload(
    user_message: str,
    user_id: int,
    role_code: str,
    department: str | None,
    history: list[dict] | None,
    response_mode: str,
) -> dict[str, Any]:
    """构建 Dify advanced-chat API 请求体（与工作流 start 节点变量对齐）"""
    return {
        "inputs": {
            "query": user_message,
            "user_id": str(user_id),
            "role_code": role_code,
            "department": department or "",
            "history": json.dumps(history, ensure_ascii=False) if history else "",
        },
        "query": user_message,
        "response_mode": response_mode,
        "user": f"user-{user_id}",
    }


def _parse_sources(data: dict[str, Any]) -> list[dict[str, str]]:
    """从 Dify 响应中提取检索来源（兼容阻塞/流式结束事件）"""
    resources = data.get("retriever_resources") or []
    if not resources:
        resources = (data.get("metadata") or {}).get("retriever_resources") or []
    sources = []
    for r in resources:
        title_path = r.get("title", "") or r.get("title_path", "")
        # 元数据无标题字段时，用片段内容前 40 字作为来源描述
        if not title_path and r.get("content"):
            title_path = r["content"][:40]
        sources.append(
            {
                "document_name": r.get("document_name", ""),
                "title_path": title_path,
            }
        )
    return sources


async def _dify_chat(
    user_message: str,
    user_id: int,
    role_code: str,
    department: str | None,
    history: list[dict] | None,
) -> dict[str, Any]:
    """调用 Dify advanced-chat 工作流（阻塞模式），返回 answer 与 sources"""
    client = await _get_client()
    url = settings.DIFY_BASE_URL.rstrip("/") + "/chat-messages"
    payload = _dify_payload(user_message, user_id, role_code, department, history, "blocking")
    resp = await client.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {settings.DIFY_API_KEY}"},
        timeout=settings.DIFY_WORKFLOW_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    return {
        "answer": data.get("answer") or "",
        "sources": _parse_sources(data),
    }


async def _dify_chat_stream(
    user_message: str,
    user_id: int,
    role_code: str,
    department: str | None,
    history: list[dict] | None,
) -> AsyncGenerator[str, None]:
    """调用 Dify advanced-chat 工作流（流式模式），逐块产出回答文本"""
    client = await _get_client()
    url = settings.DIFY_BASE_URL.rstrip("/") + "/chat-messages"
    payload = _dify_payload(user_message, user_id, role_code, department, history, "streaming")
    # 流式读取需要更宽松的读超时，避免长回答中途断开
    timeout = httpx.Timeout(settings.DIFY_WORKFLOW_TIMEOUT, read=120.0)
    async with client.stream(
        "POST",
        url,
        json=payload,
        headers={"Authorization": f"Bearer {settings.DIFY_API_KEY}"},
        timeout=timeout,
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.startswith("data: "):
                continue
            raw = line[6:]
            if raw == "[DONE]":
                break
            try:
                chunk = json.loads(raw)
            except json.JSONDecodeError:
                continue
            # 仅产出增量回答（message 事件），其余事件忽略
            if chunk.get("event") in ("message", "agent_message"):
                delta = chunk.get("answer")
                if delta:
                    yield delta


def _build_context(docs: list[tuple[str, str, str]]) -> str:
    """将检索到的文档块拼接为上下文"""
    if not docs:
        return "（未找到相关内部资料）"

    parts = []
    for i, (content, title, doc_name) in enumerate(docs, 1):
        # 截断过长的文档块
        snippet = content[:600] + ("..." if len(content) > 600 else "")
        parts.append(f"[资料{i}] 来源：{doc_name} / {title}\n{snippet}")

    return "\n\n".join(parts)


async def query_rag(
    user_message: str,
    user_id: int,
    role_code: str,
    department: str | None,
    history: list[dict] | None = None,
) -> dict[str, Any]:
    """RAG 问答（阻塞模式）：优先 Dify 工作流，失败回退本地 ChromaDB + LLM

    流程：
    1. Dify 工作流一站式检索 + 生成（若已配置）
    2. 回退：ChromaDB 向量检索 Top-K 文档块 → 拼接上下文构建 RAG Prompt
    3. 调用 DeepSeek 生成回答

    Returns:
        包含 answer/sources/consume_time 的字典
    """
    start = time.time()

    # 优先走 Dify 工作流（检索 + 生成一站式），失败时回退本地 RAG
    if _dify_enabled():
        try:
            async with _semaphore:
                result = await _dify_chat(user_message, user_id, role_code, department, history)
            result["consume_time"] = int((time.time() - start) * 1000)
            logger.info(
                "Dify 工作流完成: {} 个来源, 耗时={}ms",
                len(result["sources"]),
                result["consume_time"],
            )
            return result
        except Exception as e:
            logger.warning("Dify 工作流调用失败({})，回退本地 RAG", e)

    async with _semaphore:
        try:
            # 1. 向量检索
            result = await query_knowledge(
                query_texts=[user_message],
                n_results=TOP_K,
            )
            documents = result.get("documents", [[]])[0]
            metadatas = result.get("metadatas", [[]])[0]
            distances = result.get("distances", [[]])[0]

            # 构建文档列表：(content, title, doc_name)
            docs = []
            if documents:
                for i, (doc, meta) in enumerate(zip(documents, metadatas)):
                    title = meta.get("title_path", "") if meta else ""
                    doc_name = meta.get("document_name", "") if meta else ""
                    docs.append((doc, title, doc_name))

            retrieve_ms = int((time.time() - start) * 1000)
            logger.info(
                "RAG 检索完成: {} 个结果, 最佳距离={:.3f}, 耗时={}ms",
                len(docs),
                distances[0] if distances else 99.9,
                retrieve_ms,
            )

            # 2. 无有效结果 → 兜底
            if not docs or (distances and distances[0] > 0.7):
                return _fallback_result(start, user_message)

            # 3. 构建 RAG Prompt
            context = _build_context(docs)
            messages = [
                {"role": "system", "content": RAG_SYSTEM_PROMPT},
                {"role": "user", "content": f"【参考资料】\n{context}\n\n【用户问题】\n{user_message}"},
            ]

            # 4. 调用云端 LLM 生成
            client = await _get_client()
            resp = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": 1024,
                },
                headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"},
            )
            resp.raise_for_status()

            answer = resp.json()["choices"][0]["message"]["content"]

            consume_ms = int((time.time() - start) * 1000)
            return {
                "answer": answer,
                "sources": [
                    {
                        "document_name": meta.get("document_name", ""),
                        "title_path": meta.get("title_path", ""),
                    }
                    for _, meta in zip(documents, metadatas) if meta
                ] if metadatas else [],
                "consume_time": consume_ms,
            }

        except Exception as e:
            logger.error("RAG 本地检索/生成失败: {}", e)
            return _fallback_result(start, user_message)


async def query_rag_stream(
    user_message: str,
    user_id: int,
    role_code: str,
    department: str | None,
    history: list[dict] | None = None,
) -> AsyncGenerator[str, None]:
    """RAG 流式输出：优先 Dify 工作流流式，失败回退本地实现

    回退路径：ChromaDB 检索 → 优先真实流式（DeepSeek stream API），失败时回退伪流式。
    """
    start = time.time()

    # 优先走 Dify 工作流流式输出，失败时回退本地 RAG
    if _dify_enabled():
        try:
            async for chunk in _dify_chat_stream(
                user_message, user_id, role_code, department, history
            ):
                yield chunk
            return
        except Exception as e:
            logger.warning("Dify 工作流流式失败({})，回退本地 RAG 流式", e)

    async with _semaphore:
        try:
            # 1. 向量检索
            result = await query_knowledge(
                query_texts=[user_message],
                n_results=TOP_K,
            )
            documents = result.get("documents", [[]])[0]
            metadatas = result.get("metadatas", [[]])[0]
            distances = result.get("distances", [[]])[0]

            docs = []
            if documents:
                for doc, meta in zip(documents, metadatas):
                    title = meta.get("title_path", "") if meta else ""
                    doc_name = meta.get("document_name", "") if meta else ""
                    docs.append((doc, title, doc_name))

            # 2. 无有效结果
            if not docs or (distances and distances[0] > 0.7):
                fallback = _build_fallback(user_message)
                yield fallback
                return

            # 3. 构建 Prompt
            context = _build_context(docs)
            messages = [
                {"role": "system", "content": RAG_SYSTEM_PROMPT},
                {"role": "user", "content": f"【参考资料】\n{context}\n\n【用户问题】\n{user_message}"},
            ]

            # 4. 尝试流式调用
            try:
                client = await _get_client()
                async with client.stream(
                    "POST",
                    f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                    json={
                        "model": settings.DEEPSEEK_MODEL,
                        "messages": messages,
                        "temperature": 0.3,
                        "max_tokens": 1024,
                        "stream": True,
                    },
                    headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}"},
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if line.startswith("data: ") and line != "data: [DONE]":
                            import json
                            chunk = json.loads(line[6:])
                            delta = chunk["choices"][0].get("delta", {}).get("content")
                            if delta:
                                yield delta
                    return
            except Exception:
                logger.warning("RAG 流式输出失败，回退伪流式")

            # 5. 回退：阻塞调用后切分输出
            result = await query_rag(user_message, user_id, role_code, department, history)
            answer = result["answer"]
            segments = __import__("re").split(r"(?<=[。！？\n])", answer)
            for seg in segments:
                if seg.strip():
                    yield seg

        except Exception as e:
            logger.error("RAG 流式调用失败: {}", e)
            fallback = _build_fallback(user_message)
            yield fallback


def _fallback_result(start: float, user_message: str) -> dict:
    """生成带领域检测的兜底结果"""
    answer = _build_fallback(user_message)
    return {
        "answer": answer,
        "sources": [],
        "consume_time": int((time.time() - start) * 1000),
    }


async def is_available() -> bool:
    """检查 RAG 服务是否可用

    RAG 服务主路径为 Dify 工作流，先探测 Dify Service API 连通性；
    未启用 Dify 时回退探测本地 ChromaDB 检索链路。
    """
    if _dify_enabled():
        return await is_dify_available()

    try:
        # 检查 ChromaDB 是否可达
        result = await query_knowledge(query_texts=["测试"], n_results=1)
        if result.get("documents") is not None:
            return True
    except Exception:
        pass
    return False


async def is_dify_available() -> bool:
    """探测 Dify Service API 连通性

    使用 GET /parameters 轻量端点（仅返回应用参数，不执行工作流），
    校验 Dify 服务可达且 API Key 有效。
    """
    try:
        client = await _get_client()
        url = settings.DIFY_BASE_URL.rstrip("/") + "/parameters"
        resp = await client.get(
            url,
            headers={"Authorization": f"Bearer {settings.DIFY_API_KEY}"},
            timeout=5.0,
        )
        return resp.status_code == 200
    except Exception:
        return False


async def close_client() -> None:
    """关闭全局 HTTP 客户端（应用关闭时调用）"""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        _client = None
