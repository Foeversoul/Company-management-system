"""修复用户密码脚本"""
import sys
sys.path.insert(0, '/app')

import asyncio
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User
from sqlalchemy import select, update


async def fix_passwords():
    passwords = {
        'boss': '123456',
        'finance': '123456',
        'employee': '123456',
    }
    
    async with AsyncSessionLocal() as db:
        for username, plain_password in passwords.items():
            # 生成新的密码哈希
            hashed = hash_password(plain_password)
            print(f"{username}: {hashed}")
            
            # 更新数据库
            result = await db.execute(
                update(User)
                .where(User.username == username)
                .values(password_hash=hashed)
            )
            print(f"  更新影响行数: {result.rowcount}")
        
        await db.commit()
        print("密码更新完成！")


if __name__ == '__main__':
    asyncio.run(fix_passwords())
