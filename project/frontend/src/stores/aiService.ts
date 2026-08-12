import { defineStore } from 'pinia'
import { ref } from 'vue'
import { aiServiceApi } from '@/api/aiService'
import type { AIProvider, ProviderInfo, ServiceStatus, SwitchResult } from '@/types/aiService'

// AI 服务全局状态：当前活跃提供商 + 各提供商可用性
export const useAiServiceStore = defineStore('aiService', () => {
  const activeProvider = ref<AIProvider>('auto')
  const providers = ref<ProviderInfo[]>([])
  const updatedBy = ref<string | null>(null)
  const updatedAt = ref<string | null>(null)
  const loading = ref(false)
  const switching = ref(false)

  /** 拉取服务状态（活跃提供商 + 可用性探测），失败保留旧值避免 UI 抖动 */
  async function loadStatus() {
    loading.value = true
    try {
      const data: ServiceStatus = await aiServiceApi.getStatus()
      activeProvider.value = data.active_provider
      providers.value = data.providers
      updatedBy.value = data.updated_by ?? null
      updatedAt.value = data.updated_at ?? null
    } catch {
      // 后端不可用时保留当前状态，管理页由调用方提示
    } finally {
      loading.value = false
    }
  }

  /** 一键切换提供商（返回完整结果），成功后刷新状态 */
  async function switchProvider(provider: AIProvider): Promise<SwitchResult> {
    if (switching.value) return { switched: false, active_provider: activeProvider.value, message: '切换进行中' }
    switching.value = true
    try {
      const result = await aiServiceApi.switchProvider(provider)
      await loadStatus()
      return result
    } finally {
      switching.value = false
    }
  }

  return {
    activeProvider, providers, updatedBy, updatedAt, loading, switching,
    loadStatus, switchProvider,
  }
})
