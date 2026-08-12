import { get } from './request'

// 日志级别（与后端白名单一致）
export type LogLevel = 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL'

// 系统日志筛选参数（与后端 /v1/logs 查询参数一一对应）
export interface SystemLogFilter {
  level?: LogLevel
  module?: string
  keyword?: string
  user_id?: number
  request_id?: string
  start_time?: string
  end_time?: string
}

// 系统日志条目
export interface SystemLogItem {
  id: number
  level: LogLevel
  module: string
  function: string
  line: number | null
  request_id: string | null
  user_id: number | null
  message: string
  detail: string | null
  created_at: string
}

// 分页结果（与后端 PageResult 一致）
export interface PageResult<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

// 日志聚合统计
export interface LogStats {
  by_level: Record<string, number>
  by_hour: { hour: string; count: number }[]
}

export const logApi = {
  /** 分页查询系统日志（仅 boss） */
  list: (params: Partial<SystemLogFilter> & { page?: number; page_size?: number }) =>
    get<PageResult<SystemLogItem>>('/v1/logs', { params }),

  /** 日志聚合统计：级别分布 + 按小时时间线（仅 boss） */
  stats: (params?: Partial<Pick<SystemLogFilter, 'module' | 'start_time' | 'end_time'>>) =>
    get<LogStats>('/v1/logs/stats', { params }),
}
