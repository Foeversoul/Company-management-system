// API 统一响应类型
export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}

// 分页结果
export interface PageResult<T = any> {
  total: number
  page: number
  page_size: number
  items: T[]
}
