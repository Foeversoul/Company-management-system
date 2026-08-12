"""工资管理路由"""
from fastapi import APIRouter, Depends

from app.api.deps import DbSession, CurrentUserDep, require_permission
from app.core.response import success
from app.schemas.salary import SalaryCreate, SalarySettleReq, SalaryUpdate, SalaryQuery
from app.services import salary_service

router = APIRouter(prefix="/salaries", tags=["工资管理"])


@router.get("", response_model=dict)
async def list_salaries(
    db: DbSession,
    user: CurrentUserDep,
    q: SalaryQuery = Depends(),
):
    """工资查询（支持数值范围模糊查询、排序、分页，自动应用数据范围权限）

    查询参数通过 SalaryQuery 从 query string 绑定，支持：
    - 精确模式：field + operator + value（如 total > 6000）
    - 范围模式：min_value / max_value（闭区间）
    - 排序：order_field + order_dir
    - 分页：page + page_size
    """
    result = await salary_service.search_salaries(db, user, q)
    return success({
        "total": result.total, "page": result.page,
        "page_size": result.page_size, "items": result.items,
    })


@router.post("", response_model=dict,
             dependencies=[Depends(require_permission("salary:create"))])
async def create_salary(req: SalaryCreate, db: DbSession, user: CurrentUserDep):
    """创建工资记录（boss/finance，权限码 salary:create）"""
    result = await salary_service.create_salary(db, user, req.model_dump())
    return success(result, "工资记录创建成功")


@router.put("/{salary_id}", response_model=dict,
            dependencies=[Depends(require_permission("salary:update"))])
async def update_salary(salary_id: int, req: SalaryUpdate, db: DbSession, user: CurrentUserDep):
    """更新工资记录（boss/finance，权限码 salary:update）"""
    result = await salary_service.update_salary(db, user, salary_id, req.model_dump(exclude_unset=True))
    return success(result, "更新成功")


@router.post("/settle", response_model=dict,
             dependencies=[Depends(require_permission("salary:settle"))])
async def settle_salaries(req: SalarySettleReq, db: DbSession, user: CurrentUserDep):
    """核算某月份工资记录（boss/finance，权限码 salary:settle）

    将当月全部未删除、未核算记录标记为已核算；核算后记录锁定（禁止修改/删除）。
    """
    result = await salary_service.settle_salaries(db, user, req.salary_month)
    return success(result, "工资核算完成")


@router.delete("/{salary_id}", response_model=dict,
               dependencies=[Depends(require_permission("salary:delete"))])
async def delete_salary(salary_id: int, db: DbSession, user: CurrentUserDep):
    """删除工资记录（boss/finance，权限码 salary:delete）

    逻辑删除：数据库保留记录但标记 is_deleted=true；已核算记录禁止删除。
    """
    result = await salary_service.delete_salary(db, user, salary_id)
    return success(result, "工资记录删除成功")
