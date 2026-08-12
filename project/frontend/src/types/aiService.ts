// AI 服务提供商切换相关类型定义

/** 提供商标识: auto=智能路由 cloud=云端直连 dify=Dify 平台 */
export type AIProvider = 'auto' | 'cloud' | 'dify'

/** 单个 AI 提供商元数据与实时可用性 */
export interface ProviderInfo {
  provider: AIProvider
  name: string
  description: string
  available: boolean
}

/** AI 服务当前状态 */
export interface ServiceStatus {
  active_provider: AIProvider
  providers: ProviderInfo[]
  updated_by?: string | null
  updated_at?: string | null
}

/** 切换历史条目 */
export interface SwitchLogItem {
  id: number
  operator_name: string
  from_provider: AIProvider
  to_provider: AIProvider
  status: 'success' | 'failed' | 'rolled_back'
  reason?: string | null
  created_at: string
}

/** 切换历史分页响应 */
export interface SwitchHistory {
  total: number
  page: number
  page_size: number
  items: SwitchLogItem[]
}

/** 切换结果 */
export interface SwitchResult {
  switched: boolean
  active_provider: AIProvider
  message: string
}

// 提供商展示名称与描述（前端兜底，后端可用性探测为准；名称与后端 PROVIDER_META 保持一致）
export const PROVIDER_META: Record<AIProvider, { name: string; description: string }> = {
  auto: { name: '智能路由', description: '根据问题关键词自动选择云端或 Dify' },
  cloud: { name: '云端 AI', description: 'DeepSeek-V3 大模型，擅长开放问答与复杂推理' },
  dify: { name: 'Dify 平台', description: 'Dify 工作流：知识库检索 + 生成，回答有据可依' },
}
