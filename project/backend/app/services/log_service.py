"""系统日志业务服务

核心组件：
1. **AsyncLogWriter**：Loguru 异步落库 sink。
   - sink 仅将 record 放入 asyncio.Queue（put_nowait，满则丢弃），绝不阻塞业务事件循环
   - 后台任务按 时间/条数 触发批量插入（batch_size / flush_interval 控制）
   - 每天最多执行一次过期日志清理（LOG_DB_RETENTION_DAYS）
   - 通过 start()/stop() 与应用生命周期绑定，stop 时 flush 剩余数据
2. **查询服务**：list_system_logs / get_log_stats，供 /api/v1/logs 接口调用。
"""
import asyncio
import traceback
from contextlib import suppress
from datetime import datetime, timedelta
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.dao.system_log_dao import system_log_dao
from app.schemas.common import PageResult
from app.utils.time_utils import CN_TZ


class AsyncLogWriter:
    """日志异步落库写入器（队列 + 批量 + 自动清理）"""

    def __init__(
        self,
        batch_size: int = 50,
        flush_interval: float = 2.0,
        queue_maxsize: int = 5000,
    ) -> None:
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=queue_maxsize)
        self._task: asyncio.Task | None = None
        self._last_cleanup = 0.0

    # ---------- 生命周期 ----------
    async def start(self) -> None:
        """启动后台批量写入任务（应用启动时调用）"""
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="system-log-writer")

    async def stop(self) -> None:
        """停止后台任务并 flush 剩余日志（应用关闭时调用）"""
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        # 收尾：一次性写出队列中剩余记录
        remaining: list[dict] = []
        while not self.queue.empty():
            try:
                remaining.append(self._to_row(self.queue.get_nowait()))
            except asyncio.QueueEmpty:
                break
        await self._persist(remaining)

    # ---------- Loguru sink ----------
    def sink(self, message) -> None:
        """Loguru sink 回调：同步入队，队列满时丢弃（保护主业务链路）"""
        try:
            self.queue.put_nowait(message.record)
        except asyncio.QueueFull:
            pass  # 日志量突增时优先保证业务可用，丢弃部分日志可接受

    # ---------- 内部实现 ----------
    async def _run(self) -> None:
        while True:
            try:
                record = await asyncio.wait_for(
                    self.queue.get(), timeout=self.flush_interval
                )
            except asyncio.TimeoutError:
                record = None
            if record is None:
                # 空闲窗口：顺带执行每日过期清理
                await self._maybe_cleanup()
                continue
            batch = [record]
            while len(batch) < self.batch_size:
                try:
                    batch.append(self.queue.get_nowait())
                except asyncio.QueueEmpty:
                    break
            await self._persist([self._to_row(r) for r in batch])

    async def _persist(self, records: list[dict]) -> None:
        """批量写入 DB，失败仅告警不影响业务"""
        if not records:
            return
        try:
            async with AsyncSessionLocal() as db:
                await system_log_dao.bulk_create(db, records)
                await db.commit()
        except Exception as e:  # noqa: BLE001 落库失败不应影响主流程
            logger.warning("系统日志落库失败（{}条）: {}", len(records), e)

    async def _maybe_cleanup(self) -> None:
        """每天最多执行一次过期日志清理（避免频繁扫表）"""
        now_mono = asyncio.get_event_loop().time()
        if now_mono - self._last_cleanup < 86400:
            return
        self._last_cleanup = now_mono
        cutoff = (datetime.now(CN_TZ) - timedelta(days=settings.LOG_DB_RETENTION_DAYS))
        try:
            async with AsyncSessionLocal() as db:
                deleted = await system_log_dao.cleanup(db, cutoff.replace(tzinfo=None))
                await db.commit()
            if deleted:
                logger.info("清理过期系统日志 {} 条", deleted)
        except Exception as e:  # noqa: BLE001
            logger.warning("系统日志清理失败: {}", e)

    @staticmethod
    def _to_row(record: dict) -> dict[str, Any]:
        """Loguru record → system_logs 行（东八区时间、异常转堆栈文本）"""
        level = record.get("level")
        level_name = level.name if hasattr(level, "name") else str(level)
        extra = record.get("extra") or {}
        created = record.get("time")
        if created is None:
            created = datetime.now(CN_TZ)
        elif created.tzinfo is None:
            created = created.replace(tzinfo=CN_TZ)
        else:
            created = created.astimezone(CN_TZ)
        return {
            "level": level_name,
            "module": str(record.get("name") or "")[:128],
            "function": str(record.get("function") or "")[:128],
            "line": record.get("line"),
            "request_id": extra.get("request_id"),
            "user_id": extra.get("user_id"),
            "message": str(record.get("message") or "")[:512],
            "detail": AsyncLogWriter._format_exception(record.get("exception")),
            "created_at": created.replace(tzinfo=None),
        }

    @staticmethod
    def _format_exception(exception: Any) -> str | None:
        """Loguru 异常元组 (type, value, tb) → 完整堆栈文本"""
        if not exception:
            return None
        try:
            return "".join(traceback.format_exception(*exception))
        except (TypeError, ValueError):
            return str(exception)


# 全局单例：main.py 生命周期中 start/stop，并作为 db_sink 传入 setup_logging
log_writer = AsyncLogWriter()


def _serialize_log(log) -> dict:
    """system_logs ORM 实体 → API 字典（时间 ISO 化）"""
    return {
        "id": log.id,
        "level": log.level,
        "module": log.module,
        "function": log.function,
        "line": log.line,
        "request_id": log.request_id,
        "user_id": log.user_id,
        "message": log.message,
        "detail": log.detail,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


async def list_system_logs(
    db: AsyncSession,
    *,
    level: str | None = None,
    module: str | None = None,
    keyword: str | None = None,
    user_id: int | None = None,
    request_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PageResult:
    """分页查询系统日志（按时间/级别/模块/用户/关键词组合筛选）"""
    rows, total = await system_log_dao.search(
        db,
        level=level, module=module, keyword=keyword,
        user_id=user_id, request_id=request_id,
        start_time=start_time, end_time=end_time,
        page=page, page_size=page_size,
    )
    return PageResult(
        total=total, page=page, page_size=page_size,
        items=[_serialize_log(l) for l in rows],
    )


async def get_log_stats(
    db: AsyncSession,
    *,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    module: str | None = None,
) -> dict:
    """日志聚合统计（级别分布 + 按小时时间线）"""
    return await system_log_dao.stats(
        db, start_time=start_time, end_time=end_time, module=module
    )
