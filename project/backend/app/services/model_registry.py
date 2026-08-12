"""模型注册表与降级编排

集中维护各模型的静态元数据（名称、特性、延迟等级），
并提供带降级链的调用编排，避免在 chat_service 中散落 if-else。

职责：
1. 提供模型列表及实时可用性（委托各 LLM 服务的 is_available）
2. 按降级链执行调用，失败时自动切换到备用模型
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from app.services import (
    circuit_breaker,
    cloud_llm_service,
    rag_service,
)
from app.services.model_router import RouteTarget


@dataclass
class ModelDescriptor:
    """模型静态属性描述"""
    target: RouteTarget
    name: str
    description: str
    capabilities: list[str] = field(default_factory=list)
    supports_stream: bool = True
    latency_level: str = "低"


# 模型注册表：集中维护展示信息，避免多处硬编码
REGISTRY: dict[RouteTarget, ModelDescriptor] = {
    RouteTarget.CLOUD: ModelDescriptor(
        target=RouteTarget.CLOUD,
        name="云端模型",
        description="DeepSeek-V3 大模型，擅长开放问答与复杂推理",
        capabilities=["开放问答", "复杂推理", "多轮对话"],
        supports_stream=True,
        latency_level="中",
    ),
    RouteTarget.RAG: ModelDescriptor(
        target=RouteTarget.RAG,
        name="知识库",
        description="基于公司内部知识库的 RAG 检索，回答有据可依",
        capabilities=["制度咨询", "政策问答", "流程说明"],
        supports_stream=False,  # Dify blocking 模式，由 chat_service 伪流式包装
        latency_level="中",
    ),
}

# 降级链：目标模型不可用时按此映射切换，终点固定为 CLOUD 避免无限循环
FALLBACK_CHAIN: dict[RouteTarget, RouteTarget] = {
    RouteTarget.RAG: RouteTarget.CLOUD,
    RouteTarget.CLOUD: RouteTarget.CLOUD,  # cloud 无降级，靠熔断器兜底
}


async def list_models() -> list[dict[str, Any]]:
    """返回所有模型的元数据与实时可用性

    并发探测各服务可用性，避免串行等待拖慢接口响应。
    """
    # 并发探测，任一超时不阻塞其他模型
    rag_ok, cloud_ok = await asyncio.gather(
        _safe_check(rag_service.is_available),
        _safe_check(_cloud_available),
    )
    availability = {
        RouteTarget.RAG: rag_ok,
        RouteTarget.CLOUD: cloud_ok,
    }
    return [
        {
            "target": desc.target.value,
            "name": desc.name,
            "description": desc.description,
            "capabilities": desc.capabilities,
            "available": availability[desc.target],
            "supports_stream": desc.supports_stream,
            "latency_level": desc.latency_level,
        }
        for desc in REGISTRY.values()
    ]


async def _safe_check(checker) -> bool:
    """安全执行可用性探测，超时或异常时返回 False"""
    try:
        return await asyncio.wait_for(checker(), timeout=2.0)
    except Exception:
        return False


async def _cloud_available() -> bool:
    """云端可用性 = 熔断器未打开"""
    return not circuit_breaker.is_open()
