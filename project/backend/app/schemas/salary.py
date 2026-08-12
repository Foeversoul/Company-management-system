"""工资 DTO"""
from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import PageQuery


class SalaryField(str, Enum):
    """支持范围查询的工资字段枚举（白名单，防 SQL 注入）"""
    BASE_PAY = "base_pay"
    TOTAL = "total"


class CompareOp(str, Enum):
    """比较运算符枚举"""
    GT = "gt"    # >
    LT = "lt"    # <
    EQ = "eq"    # =
    GTE = "gte"  # >=
    LTE = "lte"  # <=


class OrderField(str, Enum):
    """排序字段白名单"""
    BASE_PAY = "base_pay"
    TOTAL = "total"
    SALARY_MONTH = "salary_month"


class OrderDir(str, Enum):
    ASC = "asc"
    DESC = "desc"


class SalaryCreate(BaseModel):
    user_id: int
    salary_month: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="YYYY-MM")
    base_pay: Decimal = Field(default=0, ge=0)
    bonus: Decimal = Field(default=0, ge=0)
    deduction: Decimal = Field(default=0, ge=0)


class SalaryUpdate(BaseModel):
    base_pay: Decimal | None = Field(None, ge=0)
    bonus: Decimal | None = Field(None, ge=0)
    deduction: Decimal | None = Field(None, ge=0)


class SalarySettleReq(BaseModel):
    """工资核算请求：按月份批量核算当月全部工资记录"""
    salary_month: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="核算月份 YYYY-MM")


class SalaryQuery(PageQuery):
    """工资查询参数（支持数值范围模糊查询 + 排序 + 字段选择）

    两种查询模式互斥：
    - 精确模式：field + operator + value（如 total > 6000）
    - 范围模式：min_value / max_value（闭区间，如 3000~8000）
    """
    user_id: int | None = None
    department: str | None = None
    salary_month: str | None = None

    # 数值范围模糊查询参数
    field: SalaryField | None = Field(None, description="查询字段：base_pay 或 total")
    operator: CompareOp | None = Field(None, description="比较运算符")
    value: Decimal | None = Field(None, ge=0, description="比较值（精确模式）")
    min_value: Decimal | None = Field(None, ge=0, description="范围下界（闭区间）")
    max_value: Decimal | None = Field(None, ge=0, description="范围上界（闭区间）")

    # 排序参数
    order_field: OrderField = Field(OrderField.SALARY_MONTH, description="排序字段")
    order_dir: OrderDir = Field(OrderDir.DESC, description="排序方向")

    @model_validator(mode="after")
    def validate_query_mode(self):
        """校验查询模式互斥与参数完整性"""
        has_partial_single = self.field is not None or self.operator is not None or self.value is not None
        has_full_single = self.field is not None and self.operator is not None and self.value is not None
        has_range = self.min_value is not None or self.max_value is not None

        # 单值模式必须三要素齐全
        if has_partial_single and not has_full_single:
            raise ValueError("单值查询需同时提供 field、operator、value")
        # 两种模式互斥
        if has_full_single and has_range:
            raise ValueError("单值模式与范围模式不可同时使用")
        # 范围模式下 min <= max
        if has_range and self.min_value is not None and self.max_value is not None:
            if self.min_value > self.max_value:
                raise ValueError("min_value 不能大于 max_value")
        return self


class SalaryResponse(BaseModel):
    """工资查询响应（含员工姓名、部门、职位）"""
    id: int
    user_id: int
    salary_month: str
    base_pay: Decimal
    bonus: Decimal
    deduction: Decimal
    total: Decimal
    operator_id: int
    real_name: str = Field("", description="员工姓名")
    department: str | None = Field(None, description="部门")
    role_name: str = Field("", description="职位（取自角色名称）")
    create_time: datetime
    model_config = {"from_attributes": True}
