"""测试遗留数据清理脚本（E2 交付）

清理历史回归测试（C2/C3/C4 的 e2e_api_test.ps1、AI 路由 e2e）遗留的测试数据，
为测试/演示数据提供统一、可重复的清理策略。

清理范围（均带测试特征标记，不影响种子与真实业务数据）：
1. ``announcements``        表：title LIKE 'E2E-%'（e2e 脚本统一命名约定）
2. ``salaries``             表：salary_month >= '2099-01'（e2e 脚本使用 2099+ 年份规避唯一键冲突）
3. ``operation_logs``       表：与被删公告 / 工资关联的审计日志
4. ``ai_service_switch_logs``表：--all-switch-logs 时清空全部（本项目历史切换日志均为测试/演示产生）
5. Redis 会话记忆：``chat:session/summary/rounds:test-*``（e2e 固定使用 test- 前缀 session）

用法（在 backend 容器内执行）：
    python scripts/cleanup_test_data.py --dry-run   # 仅统计，不删除
    python scripts/cleanup_test_data.py              # 直接执行清理
    python scripts/cleanup_test_data.py --all-switch-logs  # 连同全部切换日志一起清理
"""
import argparse
import asyncio
import sys
from pathlib import Path

# 确保项目根目录在 Python 路径中
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from loguru import logger
from sqlalchemy import delete, or_, select

from app.core.database import AsyncSessionLocal, engine
from app.core.redis_client import redis_client
from app.models.ai_service import AIServiceSwitchLog
from app.models.announcement import Announcement
from app.models.operation_log import OperationLog
from app.models.salary import Salary

# e2e 脚本统一使用的测试标记（与 e2e_api_test.ps1 / test_e2e_router.py 约定保持一致）
E2E_ANNOUNCEMENT_PREFIX = "E2E-"
E2E_SALARY_MIN_MONTH = "2099-01"
# 测试会话固定使用 test- 前缀（如 test-e2e-v1）
REDIS_TEST_PATTERNS = [
    "chat:session:test-*",
    "chat:summary:test-*",
    "chat:rounds:test-*",
]


async def cleanup_mysql(session, dry_run: bool, clean_switch_logs: bool) -> dict[str, int]:
    """清理 MySQL 中的测试遗留数据，返回 {表名: 删除条数}"""
    stats: dict[str, int] = {}

    # 1. 公告：标题带 E2E- 前缀（e2e_api_test.ps1 创建时统一加前缀）
    ann_ids = (await session.execute(
        select(Announcement.id).where(Announcement.title.like(f"{E2E_ANNOUNCEMENT_PREFIX}%"))
    )).scalars().all()
    if ann_ids:
        if not dry_run:
            await session.execute(delete(Announcement).where(Announcement.id.in_(ann_ids)))
        stats["announcements"] = len(ann_ids)

    # 2. 工资：月份 >= 2099（e2e 使用 2099+ 年份生成唯一月份）
    sal_ids = (await session.execute(
        select(Salary.id).where(Salary.salary_month >= E2E_SALARY_MIN_MONTH)
    )).scalars().all()
    if sal_ids:
        if not dry_run:
            await session.execute(delete(Salary).where(Salary.id.in_(sal_ids)))
        stats["salaries"] = len(sal_ids)

    # 3. 审计日志：仅清理与被删目标关联的记录（不误伤其他操作日志）
    removed_ids = list(ann_ids) + list(sal_ids)
    if removed_ids:
        conditions = []
        if ann_ids:
            conditions.append(
                (OperationLog.target_table == "announcements") & OperationLog.target_id.in_(ann_ids)
            )
        if sal_ids:
            conditions.append(
                (OperationLog.target_table == "salaries") & OperationLog.target_id.in_(sal_ids)
            )
        if not dry_run:
            await session.execute(delete(OperationLog).where(or_(*conditions)))
        stats["operation_logs"] = len(removed_ids)

    # 4. 切换日志：--all-switch-logs 时清空全部（本项目切换历史均来自测试/演示）
    if clean_switch_logs:
        total = (await session.execute(select(AIServiceSwitchLog.id))).scalars().all()
        if total:
            if not dry_run:
                await session.execute(delete(AIServiceSwitchLog))
            stats["ai_service_switch_logs"] = len(total)

    return stats


async def cleanup_redis(dry_run: bool) -> int:
    """清理 Redis 中测试会话记忆键，返回删除键数"""
    keys: list[str] = []
    for pattern in REDIS_TEST_PATTERNS:
        async for key in redis_client.scan_iter(match=pattern, count=50):
            keys.append(key)
    if keys and not dry_run:
        await redis_client.delete(*keys)
    return len(keys)


async def main() -> None:
    parser = argparse.ArgumentParser(description="清理历史回归测试遗留数据")
    parser.add_argument("--dry-run", action="store_true", help="仅统计待清理数据，不执行删除")
    parser.add_argument("--all-switch-logs", action="store_true", help="同时清空全部 AI 服务切换历史")
    args = parser.parse_args()

    try:
        async with AsyncSessionLocal() as session:
            mysql_stats = await cleanup_mysql(session, args.dry_run, args.all_switch_logs)
            redis_count = await cleanup_redis(args.dry_run)
            if not args.dry_run:
                await session.commit()
    finally:
        await engine.dispose()
        await redis_client.aclose()

    mode = "待清理（dry-run）" if args.dry_run else "已清理"
    logger.info("===== {} =====", mode)
    for table, count in mysql_stats.items():
        logger.info("{:24s} {} 条", table, count)
    logger.info("{:24s} {} 个键", "redis 测试会话", redis_count)
    total = sum(mysql_stats.values()) + redis_count
    if total == 0:
        logger.info("没有发现测试遗留数据，无需清理")


asyncio.run(main())
