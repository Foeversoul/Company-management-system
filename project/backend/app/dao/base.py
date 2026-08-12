"""DAO 基类：泛型 CRUD 模板

所有具体 DAO 继承 BaseDAO，复用通用增删改查逻辑，仅扩展业务特定的查询。
"""
from typing import Any, Generic, Type, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseDAO(Generic[ModelT]):
    """泛型数据访问基类

    子类需设置 model 类属性指向具体的 ORM 模型。
    """

    model: Type[ModelT]

    def __init__(self, model: Type[ModelT] | None = None) -> None:
        if model is not None:
            self.model = model

    async def get_by_id(self, db: AsyncSession, id: int) -> ModelT | None:
        """按主键查询"""
        return await db.get(self.model, id)

    async def list_all(self, db: AsyncSession, skip: int = 0, limit: int = 20) -> list[ModelT]:
        """分页查询全部"""
        stmt = select(self.model).offset(skip).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, db: AsyncSession, obj_in: dict[str, Any]) -> ModelT:
        """创建记录"""
        db_obj = self.model(**obj_in)
        db.add(db_obj)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    async def update(self, db: AsyncSession, id: int, obj_in: dict[str, Any]) -> ModelT | None:
        """更新记录"""
        db_obj = await self.get_by_id(db, id)
        if db_obj is None:
            return None
        for field, value in obj_in.items():
            setattr(db_obj, field, value)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    async def delete(self, db: AsyncSession, id: int) -> bool:
        """物理删除记录"""
        db_obj = await self.get_by_id(db, id)
        if db_obj is None:
            return False
        await db.delete(db_obj)
        await db.flush()
        return True

    async def count(self, db: AsyncSession) -> int:
        """统计记录数"""
        from sqlalchemy import func
        stmt = select(func.count()).select_from(self.model)
        result = await db.execute(stmt)
        return result.scalar() or 0
