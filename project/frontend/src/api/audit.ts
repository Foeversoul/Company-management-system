import { get } from './request'

// 权限检查结果过滤类型
export type PermissionCheckResult = 'success' | 'denied'

// 审计日志筛选参数（与后端 /audit/logs 查询参数一一对应）
export interface AuditLogFilter {
  user_id?: number
  operation_type?: string
  module?: string
  result?: 'success' | 'failed'
  target_table?: string
  start_time?: string
  end_time?: string
  keyword?: string
}

// 审计日志条目
export interface AuditLogItem {
  id: number
  user_id: number
  user_name: string | null
  module: string | null
  operation_type: string
  target_table: string
  target_id: number | null
  detail: string | null
  result: 'success' | 'failed'
  error_message: string | null
  before_data: Record<string, any> | null
  after_data: Record<string, any> | null
  ip_address: string | null
  operate_time: string
}

// 分页结果（与后端 PageResult 一致）
export interface PageResult<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

// 权限检查日志条目
export interface PermissionCheckItem {
  id: number
  user_id: number
  user_name: string | null
  operation_type: string
  target_table: string
  target_id: number | null
  detail: string | null
  result: string
  error_message: string | null
  after_data: Record<string, any> | null
  ip_address: string | null
  operate_time: string
}

export const auditApi = {
  /** 分页查询操作审计日志（boss 全量，其他角色仅自身） */
  list: (params: Partial<AuditLogFilter> & { page?: number; page_size?: number }) =>
    get<PageResult<AuditLogItem>>('/v1/audit/logs', { params }),

  /** 查询权限检查事件日志（boss 可查全部，其他角色仅查自身） */
  listPermissionChecks: (params?: {
    user_id?: number
    result?: PermissionCheckResult
    limit?: number
  }) => get<PermissionCheckItem[]>('/v1/audit/permission-checks', { params }),

  /**
   * 导出审计日志（CSV / Excel）。
   * 响应为非 JSON 的 Blob，拦截器直接返回原始响应，调用方取 .data 触发下载。
   */
  exportLogs: (format: 'csv' | 'xlsx', params?: Partial<AuditLogFilter>) =>
    get<{ data: Blob }>('/v1/audit/logs/export', {
      params: { ...params, format },
      responseType: 'blob',
    }),
}
