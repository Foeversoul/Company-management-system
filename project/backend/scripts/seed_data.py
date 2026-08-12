"""种子数据初始化脚本

创建 3 个角色 + 3 个测试账号 + 基础权限数据。
用法：python scripts/seed_data.py  或  python -m scripts.seed_data
"""
import asyncio
import sys
from pathlib import Path

# 确保项目根目录在 Python 路径中
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from loguru import logger

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.announcement import Announcement
from app.models.role import Role
from app.models.user import User
from app.utils.time_utils import now_cn

# 角色种子
ROLES = [
    {"role_code": "boss", "role_name": "总裁", "description": "全公司数据访问权限"},
    {"role_code": "finance", "role_name": "财务", "description": "本部门工资数据管理权限"},
    {"role_code": "employee", "role_name": "员工", "description": "仅个人数据查看权限"},
]

# 测试账号（密码均为 123456）
USERS = [
    {"username": "boss", "password": "123456", "role_code": "boss",
     "real_name": "李总", "department": "管理层"},
    {"username": "finance", "password": "123456", "role_code": "finance",
     "real_name": "王财务", "department": "财务部"},
    {"username": "employee", "password": "123456", "role_code": "employee",
     "real_name": "张三", "department": "技术部"},
]

# 公告种子（幂等：按标题去重；发布人为 boss）
ANNOUNCEMENTS = [
    {"title": "关于 2026 年中秋节、国庆节放假安排的通知",
     "content": "根据国家法定节假日安排，中秋节 2026 年 9 月 25 日（周五）放假 1 天；"
                "国庆节 2026 年 10 月 1 日至 10 月 7 日放假调休，共 7 天。"
                "9 月 27 日（周日）、10 月 10 日（周六）上班。请各部门提前做好工作安排。",
     "status": 1, "department_scope": "all"},
    {"title": "关于 2026 年 7 月工资发放时间的通知",
     "content": "各位同事：2026 年 7 月工资将于 8 月 5 日（周三）通过银行代发，"
                "如对工资明细有疑问，请于 8 月 10 日前联系财务部（王财务）核对。",
     "status": 1, "department_scope": "all"},
    {"title": "新版差旅费用报销制度发布",
     "content": "为进一步规范差旅费用报销，公司发布新版《差旅费用报销制度》，"
                "自 2026 年 9 月 1 日起执行。差旅费报销流程、标准详见制度文件，"
                "具体可在 AI 对话中咨询或联系财务部。",
     "status": 1, "department_scope": "all"},
]


async def seed() -> None:
    from sqlalchemy import select
    
    async with AsyncSessionLocal() as db:
        # 创建角色（如果不存在）
        role_map = {}
        for r in ROLES:
            # 查询是否已存在
            result = await db.execute(select(Role).where(Role.role_code == r["role_code"]))
            existing = result.scalar_one_or_none()
            if existing:
                role_map[r["role_code"]] = existing.id
                logger.info("角色已存在: {} (id={})", r["role_code"], existing.id)
            else:
                role = Role(**r)
                db.add(role)
                await db.flush()
                role_map[r["role_code"]] = role.id
                logger.info("创建角色: {} (id={})", r["role_code"], role.id)

        # 创建用户（如果不存在）
        for u in USERS:
            result = await db.execute(select(User).where(User.username == u["username"]))
            existing = result.scalar_one_or_none()
            if existing:
                logger.info("用户已存在: {}", u["username"])
            else:
                user = User(
                    username=u["username"],
                    password_hash=hash_password(u["password"]),
                    role_id=role_map[u["role_code"]],
                    real_name=u["real_name"],
                    department=u["department"],
                    status=1,
                )
                db.add(user)
                logger.info("创建用户: {}", u["username"])

        # 创建公告（如果不存在；发布人为 boss）
        boss_result = await db.execute(select(User).where(User.username == "boss"))
        boss_user = boss_result.scalar_one_or_none()
        for a in ANNOUNCEMENTS:
            existing = await db.execute(
                select(Announcement).where(Announcement.title == a["title"])
            )
            if existing.scalar_one_or_none():
                logger.info("公告已存在: {}", a["title"])
                continue
            if boss_user is None:
                logger.warning("boss 用户不存在，跳过公告: {}", a["title"])
                continue
            db.add(Announcement(
                title=a["title"],
                content=a["content"],
                publisher_id=boss_user.id,
                publish_time=now_cn(),
                status=a["status"],
                department_scope=a["department_scope"],
            ))
            logger.info("创建公告: {}", a["title"])

        await db.commit()
        logger.info("种子数据初始化完成，测试账号: boss/finance/employee，密码均为 123456")


async def main() -> None:
    from app.core.database import engine

    logger.info("开始写入种子数据...")
    try:
        await seed()
    finally:
        # 释放数据库连接池，避免事件循环关闭后残留连接清理触发 "Event loop is closed"
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
