import { get, post, put, del } from './request'

// 工资字段类型（范围查询可选字段）
export type SalaryField = 'base_pay' | 'total'
// 比较运算符类型
export type CompareOp = 'gt' | 'lt' | 'eq' | 'gte' | 'lte'
// 排序字段类型
export type OrderField = 'base_pay' | 'total' | 'salary_month'
export type OrderDir = 'asc' | 'desc'

// 工资查询参数（与后端 SalaryQuery 一一对应）
export interface SalaryQueryParams {
  page?: number
  page_size?: number
  salary_month?: string
  department?: string
  field?: SalaryField
  operator?: CompareOp
  value?: number | string
  min_value?: number | string
  max_value?: number | string
  order_field?: OrderField
  order_dir?: OrderDir
}

// 分页结果
export interface PageResult<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

// 工资记录（含员工信息）
export interface SalaryItem {
  id: number
  user_id: number
  salary_month: string
  base_pay: string
  bonus: string
  deduction: string
  total: string
  operator_id: number
  real_name: string
  department: string | null
  role_name: string
  create_time: string
  /** 是否已核算（已核算记录关联使用中，禁止删除） */
  is_settled?: boolean
}

// 保存的查询条件（localStorage 结构）
export interface SavedQuery {
  name: string
  params: SalaryQueryParams
}

// 工资接口
export const salaryApi = {
  /** 工资范围查询（支持分页/排序/数值范围，get 已自动解包 data） */
  list: (params: SalaryQueryParams = {}) =>
    get<PageResult<SalaryItem>>('/v1/salaries', { params }),

  create: (data: any) => post('/v1/salaries', data),
  update: (id: number, data: any) => put(`/v1/salaries/${id}`, data),
  /** 删除工资记录（逻辑删除，仅 boss/finance；已核算记录后端会拒绝） */
  remove: (id: number) => del(`/v1/salaries/${id}`),
  /** 核算指定月份工资（批量标记已核算，核算后锁定禁止修改/删除；仅 boss/finance） */
  settle: (salary_month: string) =>
    post<{ salary_month: string; count: number }>('/v1/salaries/settle', { salary_month }),
}
