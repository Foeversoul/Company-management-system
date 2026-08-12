"""AI 服务提供商抽象层与管理服务

统一云端大模型（DeepSeek 直连）与 Dify 平台两种 AI 提供商，提供：
1. **统一接口抽象层**：provider_chat / provider_chat_stream 屏蔽底层 API 差异
2. **状态管理**：当前活跃提供商持久化到 DB（ai_service_configs），Redis 缓存快速读取
3. **事务性切换**：探测可用性 → 更新配置 → 同步缓存，任一步失败自动回滚并记录
4. **切换历史**：每次操作写入 ai_service_switch_logs
5. **审计日志**：切换写入 operation_logs，并记录 loguru 系统日志（操作人/时间/前后状态）
"""
import asyncio
from enum import Enum
from typing import Any, AsyncGenerator

from loguru import logger

from app.core.redis_client import redis_client
from app.dao.ai_service_dao import ai_service_config_dao, ai_service_switch_log_dao
from app.dao.operation_log_dao import operation_log_dao
from app.services import circuit_breaker, cloud_llm_service, rag_service
from app.services.data_scope import CurrentUser
from app.utils.time_utils import now_cn

# Redis 缓存键：实时活跃提供商（无 DB 场景下的快速读取）
REDIS_KEY = "ai_service:active_provider"
# 单行配置表主键
CONFIG_ID = 1

_VALID = ("auto", "cloud", "dify")


class AIProvider(str, Enum):
    """AI 服务提供商枚举"""

    AUTO = "auto"    # 智能路由：按问题关键词自动选择
    CLOUD = "cloud"  # 云端 AI：DeepSeek-V3 直连
    DIFY = "dify"    # Dify 平台：知识库检索 + 工作流生成


PROVIDER_META: dict[AIProvider, dict[str, str]] = {
    AIProvider.AUTO: {
        "name": "智能路由",
        "description": "根据问题关键词自动选择云端或 Dify",
    },
    AIProvider.CLOUD: {
        "name": "云端 AI",
        "description": "DeepSeek-V3 大模型，擅长开放问答与复杂推理",
    },
    AIProvider.DIFY: {
        "name": "Dify 平台",
        "description": "Dify 工作流：知识库检索 + 生成，回答有据可依",
    },
}


# ===== 表结构初始化（应用启动时幂等执行，兼容已初始化的数据库） =====
_INIT_DDL = """
CREATE TABLE IF NOT EXISTS ai_service_configs (
    id               BIGINT PRIMARY KEY COMMENT '主键，恒为 1',
    active_provider  VARCHAR(16) NOT NULL DEFAULT 'auto' COMMENT '活跃 AI 提供商: auto/cloud/dify',
    updated_by       BIGINT DEFAULT NULL COMMENT '最后更新人 ID',
    updated_by_name  VARCHAR(64) DEFAULT NULL COMMENT '最后更新人姓名',
    update_time      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 服务提供商配置表';

INSERT INTO ai_service_configs (id, active_provider)
VALUES (1, 'auto')
ON DUPLICATE KEY UPDATE id = id;

CREATE TABLE IF NOT EXISTS ai_service_switch_logs (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    operator_id   BIGINT NOT NULL COMMENT '操作人 ID',
    operator_name VARCHAR(64) NOT NULL COMMENT '操作人姓名',
    from_provider VARCHAR(16) NOT NULL COMMENT '切换前提供商',
    to_provider   VARCHAR(16) NOT NULL COMMENT '切换后提供商',
    status        VARCHAR(16) NOT NULL COMMENT '结果: success/failed/rolled_back',
    reason        VARCHAR(255) DEFAULT NULL COMMENT '说明/失败原因',
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '切换时间',
    INDEX idx_operator (operator_id),
    INDEX idx_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 服务切换历史表';
"""


async def init_tables() -> None:
    """幂等创建 AI 服务相关表并确保默认配置行（在应用启动时调用）"""
    from sqlalchemy import text

    from app.core.database import engine

    async with engine.begin() as conn:
        for stmt in _INIT_DDL.split(";"):
            if stmt.strip():
                await conn.execute(text(stmt.strip()))
    logger.info("AI 服务表结构初始化完成")


# ===== 状态管理 =====
async def get_active_provider(db=None) -> AIProvider:
    """读取当前活跃提供商

    传入 db 时以数据库为准（真值），否则读 Redis 缓存快速返回。
    """
    if db is not None:
        cfg = await ai_service_config_dao.get_config(db)
        if cfg and cfg.active_provider in _VALID:
            return AIProvider(cfg.active_provider)
        return AIProvider.AUTO
    try:
        val = await redis_client.get(REDIS_KEY)
        if val and val in _VALID:
            return AIProvider(val)
    except Exception:
        pass
    return AIProvider.AUTO


async def _set_cache(provider: AIProvider) -> None:
    """同步活跃提供商到 Redis 缓存"""
    await redis_client.set(REDIS_KEY, provider.value)


# ===== 可用性探测 =====
async def check_provider_available(provider: AIProvider) -> bool:
    """探测提供商可用性（切换前置校验与状态展示共用）"""
    if provider == AIProvider.CLOUD:
        # 云端可用性 = 熔断器未打开
        return not circuit_breaker.is_open()
    if provider == AIProvider.DIFY:
        try:
            return await asyncio.wait_for(rag_service.is_available(), timeout=2.0)
        except Exception:
            return False
    return True  # auto 恒可用


# ===== 统一接口抽象层 =====
async def provider_chat(
    provider: AIProvider,
    message: str,
    user: CurrentUser,
    history: list[dict],
) -> dict[str, Any]:
    """统一 AI 调用入口（阻塞），返回 {answer, sources}

    - CLOUD：DeepSeek 直连
    - DIFY / AUTO：Dify 工作流（内含本地 RAG 兜底）
    """
    if provider == AIProvider.CLOUD:
        result = await cloud_llm_service.chat_completion(
            history + [{"role": "user", "content": message}]
        )
        return {"answer": result["content"], "sources": []}
    return await rag_service.query_rag(
        message, user.user_id, user.role_code, user.department, history
    )


async def provider_chat_stream(
    provider: AIProvider,
    message: str,
    user: CurrentUser,
    history: list[dict],
) -> AsyncGenerator[str, None]:
    """统一 AI 调用入口（流式），逐块产出回答文本"""
    if provider == AIProvider.CLOUD:
        full_messages = history + [{"role": "user", "content": message}]
        async for chunk in cloud_llm_service.chat_stream(full_messages):
            yield chunk
        return
    async for chunk in rag_service.query_rag_stream(
        message, user.user_id, user.role_code, user.department, history
    ):
        yield chunk


# ===== 状态查询 =====
async def get_status(db) -> dict[str, Any]:
    """查询 AI 服务当前状态：活跃提供商 + 各提供商实时可用性 + 更新人信息"""
    active = await get_active_provider(db=db)
    # 并发探测各提供商可用性，避免串行拖慢响应
    available = await asyncio.gather(
        *[check_provider_available(p) for p in PROVIDER_META]
    )
    providers = [
        {
            "provider": p.value,
            "name": meta["name"],
            "description": meta["description"],
            "available": ok,
        }
        for p, meta, ok in zip(PROVIDER_META.keys(), PROVIDER_META.values(), available)
    ]
    cfg = await ai_service_config_dao.get_config(db)
    return {
        "active_provider": active.value,
        "providers": providers,
        "updated_by": cfg.updated_by_name if cfg else None,
        "updated_at": cfg.update_time if cfg else None,
    }


# ===== 切换（事务性 + 回滚 + 历史 + 审计） =====
async def switch_provider(
    db,
    user: CurrentUser,
    to_provider: str,
) -> dict[str, Any]:
    """切换 AI 服务提供商

    事务保证：
    1. 探测目标可用性，不可用直接拒绝且不改状态
    2. 更新 DB 配置（与历史日志同事务）
    3. 同步 Redis 缓存；缓存失败则回滚 DB 配置，并记录 rolled_back
    任一步骤异常均不会留下半切换状态。
    """
    target = AIProvider(to_provider)
    old = await get_active_provider(db=db)

    if target == old:
        return {
            "switched": False,
            "active_provider": old.value,
            "message": f"当前已处于「{PROVIDER_META[target]['name']}」，无需切换",
        }

    try:
        # 1. 前置探测：目标服务不可用则拒绝，不写入任何变更
        if not await check_provider_available(target):
            await _write_switch_log(db, user, old.value, target.value, "failed", "目标服务不可用")
            logger.warning(
                "AI 服务切换被拒绝: {} → {}，原因: 目标服务不可用，操作人 {} ({})",
                old.value, target.value, user.real_name, user.user_id,
            )
            return {
                "switched": False,
                "active_provider": old.value,
                "message": f"「{PROVIDER_META[target]['name']}」当前不可用，切换失败",
            }

        # 2. 更新 DB 配置（单行 id=1）
        cfg = await ai_service_config_dao.ensure_default(db)
        cfg.active_provider = target.value
        cfg.updated_by = user.user_id
        cfg.updated_by_name = user.real_name
        # 显式写入东八区时间，与切换历史 created_at(now_cn) 同源，避免 MySQL
        # CURRENT_TIMESTAMP(UTC) 与前端本地时间相差 8 小时
        cfg.update_time = now_cn()
        await db.flush()

        # 3. 同步 Redis 缓存，失败则回滚 DB 配置
        try:
            await _set_cache(target)
        except Exception as cache_err:
            cfg.active_provider = old.value
            await db.flush()
            await _write_switch_log(
                db, user, old.value, target.value, "rolled_back",
                f"缓存同步失败: {cache_err}",
            )
            logger.error(
                "AI 服务切换失败并回滚: {} → {}，原因: 缓存同步失败({})，操作人 {} ({})",
                old.value, target.value, cache_err, user.real_name, user.user_id,
            )
            return {
                "switched": False,
                "active_provider": old.value,
                "message": "切换失败，已自动回滚至原状态",
            }

        # 4. 成功：记录切换历史 + 审计日志 + 系统日志
        await _write_switch_log(db, user, old.value, target.value, "success")
        await operation_log_dao.create_log(
            db,
            user_id=user.user_id,
            operation_type="update",
            target_table="ai_service_configs",
            target_id=CONFIG_ID,
            before_data={"active_provider": old.value},
            after_data={"active_provider": target.value},
        )
        logger.info(
            "AI 服务切换成功: {} → {}，操作人 {} ({}), 时间 {}",
            old.value, target.value, user.real_name, user.user_id, now_cn(),
        )
        return {
            "switched": True,
            "active_provider": target.value,
            "message": f"已切换到「{PROVIDER_META[target]['name']}」",
        }
    except Exception as e:
        logger.error("AI 服务切换异常: {} → {}，原因: {}，操作人 {}", old.value, target.value, e, user.user_id)
        await _write_switch_log(db, user, old.value, target.value, "failed", str(e))
        raise


async def _write_switch_log(
    db,
    user: CurrentUser,
    from_provider: str,
    to_provider: str,
    status: str,
    reason: str | None = None,
) -> None:
    """写入切换历史（与配置更新同事务，随请求统一提交）"""
    await ai_service_switch_log_dao.create(db, {
        "operator_id": user.user_id,
        "operator_name": user.real_name,
        "from_provider": from_provider,
        "to_provider": to_provider,
        "status": status,
        "reason": reason,
        "created_at": now_cn(),
    })


# ===== 切换历史查询 =====
async def list_switches(
    db,
    page: int,
    page_size: int,
    operator_id: int | None = None,
) -> dict[str, Any]:
    """分页查询切换历史（新→旧），可按操作人过滤（用于个人"最近使用"）"""
    items, total = await ai_service_switch_log_dao.list_page(
        db, skip=(page - 1) * page_size, limit=page_size, operator_id=operator_id
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": log.id,
                "operator_name": log.operator_name,
                "from_provider": log.from_provider,
                "to_provider": log.to_provider,
                "status": log.status,
                "reason": log.reason,
                "created_at": log.created_at,
            }
            for log in items
        ],
    }
