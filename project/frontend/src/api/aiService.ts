import { get, post } from './request'
import type { AIProvider, ServiceStatus, SwitchHistory, SwitchResult } from '@/types/aiService'

// AI 服务管理接口
export const aiServiceApi = {
  /** 查询 AI 服务当前状态：活跃提供商 + 各提供商实时可用性 */
  getStatus: () => get<ServiceStatus>('/v1/ai-service/status'),

  /** 一键切换 AI 服务提供商（事务性，失败自动回滚） */
  switchProvider: (provider: AIProvider) =>
    post<SwitchResult>('/v1/ai-service/switch', { provider }),

  /** 查询切换历史（分页，可按操作人过滤） */
  getSwitches: (page = 1, pageSize = 10, operatorId?: number) =>
    get<SwitchHistory>('/v1/ai-service/switches', {
      params: { page, page_size: pageSize, operator_id: operatorId },
    }),
}
