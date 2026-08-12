// 对话类型定义
export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  model_type?: string
  create_time?: string
  fallback_used?: boolean
}

export interface ChatResult {
  session_id: string
  answer: string
  model_type: 'cloud' | 'rag'
  structured_data?: Record<string, any>
  consume_time: number
  fallback_used?: boolean
  actual_model?: string
}

// 模型元数据与实时状态
export interface ModelInfo {
  target: string
  name: string
  description: string
  capabilities: string[]
  available: boolean
  supports_stream: boolean
  latency_level: string
}

export interface ModelListResponse {
  models: ModelInfo[]
  default: string
}

export interface StructuredOperation {
  role_required: string
  operation_type: 'select' | 'insert' | 'update' | 'delete'
  target_table: string
  conditions: string
  confidence: number
}

// ========== 对话历史记录 ==========

/** 单条对话历史记录（含时间戳、提问与回答完整内容） */
export interface HistoryItem {
  id: number
  session_id: string
  role: 'user' | 'assistant'
  content: string
  model_type?: string | null
  consume_time?: number | null
  fallback_used?: boolean
  created_at: string
}

/** 对话历史分页查询参数 */
export interface HistoryQuery {
  page: number
  page_size: number
  /** 起始时间（含），不传默认最近 24 小时 */
  start_time?: string
  /** 结束时间（含） */
  end_time?: string
  /** 按会话过滤（可选） */
  session_id?: string
}

/** 对话历史分页结果 */
export interface HistoryPage {
  total: number
  page: number
  page_size: number
  items: HistoryItem[]
}
