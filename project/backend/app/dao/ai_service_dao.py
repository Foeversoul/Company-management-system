"""AI 服务配置与切换历史数据访问层"""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.base import BaseDAO
from app.models.ai_service import AIServiceConfig, AIServiceSwitchLog


class AIServiceConfigDAO(BaseDAO[AIServiceConfig]):
    model = AIServiceConfig

    # 单行表主键固定为 1
    CONFIG_ID = 1

    async def get_config(self, db: AsyncSession) -> AIServiceConfig | None:
        """读取唯一配置行"""
        return await db.get(AIServiceConfig, self.CONFIG_ID)

    async def ensure_default(self, db: AsyncSession) -> AIServiceConfig:
        """确保配置行存在（不存在则创建默认 auto）"""
        cfg = await self.get_config(db)
        if cfg is None:
            cfg = await self.create(db, {
                "id": self.CONFIG_ID,
                "active_provider": "auto",
            })
        return cfg


class AIServiceSwitchLogDAO(BaseDAO[AIServiceSwitchLog]):
    model = AIServiceSwitchLog

    async def list_page(
        self,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 20,
        operator_id: int | None = None,
    ) -> tuple[list[AIServiceSwitchLog], int]:
        """分页查询切换历史（新→旧），返回 (列表, 总数)；可按操作人过滤"""
        base = select(AIServiceSwitchLog)
        if operator_id is not None:
            base = base.where(AIServiceSwitchLog.operator_id == operator_id)
        total = await db.scalar(
            select(func.count()).select_from(base.subquery())
        ) or 0
        stmt = (
            base.order_by(
                AIServiceSwitchLog.created_at.desc(),
                AIServiceSwitchLog.id.desc(),
            )
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all()), total


ai_service_config_dao = AIServiceConfigDAO()
ai_service_switch_log_dao = AIServiceSwitchLogDAO()
