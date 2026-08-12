import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { aiServiceApi } from '@/api/aiService'
import { useAiServiceStore } from '@/stores/aiService'

// mock AI 服务 API，隔离真实网络请求
vi.mock('@/api/aiService', () => ({
  aiServiceApi: {
    getStatus: vi.fn(),
    switchProvider: vi.fn(),
    getSwitches: vi.fn(),
  },
}))

const statusPayload = {
  active_provider: 'auto' as const,
  providers: [
    { provider: 'auto' as const, name: '智能路由', description: '自动', available: true },
    { provider: 'cloud' as const, name: '云端 AI', description: '云端', available: true },
    { provider: 'dify' as const, name: 'Dify 平台', description: 'Dify', available: false },
  ],
  updated_by: 'boss',
  updated_at: '2026-08-11 10:00:00',
}

describe('aiService store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('loadStatus 成功时更新全部状态', async () => {
    vi.mocked(aiServiceApi.getStatus).mockResolvedValue(statusPayload)
    const store = useAiServiceStore()
    await store.loadStatus()
    expect(store.activeProvider).toBe('auto')
    expect(store.providers).toHaveLength(3)
    expect(store.updatedBy).toBe('boss')
    expect(store.loading).toBe(false)
  })

  it('loadStatus 失败时保留旧值（避免 UI 抖动）', async () => {
    vi.mocked(aiServiceApi.getStatus).mockRejectedValue(new Error('network'))
    const store = useAiServiceStore()
    store.activeProvider = 'cloud'
    await store.loadStatus()
    expect(store.activeProvider).toBe('cloud')
    expect(store.loading).toBe(false)
  })

  it('switchProvider 成功后刷新状态并返回结果', async () => {
    vi.mocked(aiServiceApi.switchProvider).mockResolvedValue({
      switched: true,
      active_provider: 'cloud',
      message: 'ok',
    })
    vi.mocked(aiServiceApi.getStatus).mockResolvedValue({
      ...statusPayload,
      active_provider: 'cloud',
    })
    const store = useAiServiceStore()
    const result = await store.switchProvider('cloud')
    expect(result.switched).toBe(true)
    expect(store.activeProvider).toBe('cloud')
    expect(aiServiceApi.getStatus).toHaveBeenCalledTimes(1)
    expect(store.switching).toBe(false)
  })

  it('切换进行中时拒绝并发切换', async () => {
    let resolveSwitch!: (v: any) => void
    vi.mocked(aiServiceApi.switchProvider).mockImplementation(
      () => new Promise((r) => { resolveSwitch = r }),
    )
    const store = useAiServiceStore()
    const p1 = store.switchProvider('cloud')
    // 此时 switching=true，第二次调用直接拒绝
    const result2 = await store.switchProvider('dify')
    expect(result2.switched).toBe(false)
    expect(result2.message).toBe('切换进行中')
    resolveSwitch({ switched: true, active_provider: 'cloud', message: 'ok' })
    await p1
    expect(store.switching).toBe(false)
  })
})
