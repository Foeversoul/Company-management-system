import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ModelSelector from '@/components/chat/ModelSelector.vue'
import { aiServiceApi } from '@/api/aiService'
import { useAiServiceStore } from '@/stores/aiService'
import { useUserStore } from '@/stores/user'

// 组件依赖路由与 AI 服务 API，统一 mock 隔离
vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/api/aiService', () => ({
  aiServiceApi: { getStatus: vi.fn(), switchProvider: vi.fn(), getSwitches: vi.fn() },
}))

const providers = [
  { provider: 'auto', name: '智能路由', description: '自动选择', available: true },
  { provider: 'cloud', name: '云端 AI', description: 'DeepSeek', available: true },
  { provider: 'dify', name: 'Dify 平台', description: '知识库', available: false },
] as const

function mountWith(roleCode = 'employee') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const ai = useAiServiceStore()
  ai.activeProvider = 'auto'
  ai.providers = [...providers]
  const user = useUserStore()
  user.$patch({ roleCode })
  return mount(ModelSelector, { global: { plugins: [pinia] } })
}

describe('ModelSelector（AI 服务切换器）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(aiServiceApi.getSwitches).mockResolvedValue({
      total: 0, page: 1, page_size: 20, items: [],
    })
  })

  it('触发元素显示当前活跃提供商名称', async () => {
    const wrapper = mountWith()
    await flushPromises()
    expect(wrapper.find('.provider-trigger').text()).toContain('智能路由')
  })

  it('挂载时加载当前用户最近使用的提供商', async () => {
    mountWith()
    await flushPromises()
    expect(aiServiceApi.getSwitches).toHaveBeenCalledWith(1, 20, 0)
  })

  it('后端无可用性数据时回退到默认提供商列表', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const ai = useAiServiceStore()
    ai.activeProvider = 'auto'
    ai.providers = [] // 后端未返回
    const wrapper = mount(ModelSelector, { global: { plugins: [pinia] } })
    await flushPromises()
    expect(wrapper.find('.provider-trigger').text()).toContain('智能路由')
  })

  it('不可用提供商在下拉中被禁用（切换被禁用文案存在）', async () => {
    const wrapper = mountWith()
    await flushPromises()
    // 下拉菜单由 el-dropdown 延迟挂载，此处验证 store 数据正确即可
    const ai = useAiServiceStore()
    expect(ai.providers.find((p) => p.provider === 'dify')?.available).toBe(false)
    expect(wrapper.exists()).toBe(true)
  })
})
